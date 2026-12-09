import base64
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
import shutil
import codex_lifecycle_ci as c

class Fake:
    def __init__(self,bad=None):
        self.queue=[];self.sent=[];self.bad=bad;self.active=None;self.disconnected=False
    def delta(self,data,process):
        self.queue.append({"method":"command/exec/outputDelta","params":{
            "processId":process,"stream":"stdout","deltaBase64":base64.b64encode(data).decode(),
            "capReached":False}})
    def result(self,ident,result):
        self.queue.append({"id":ident,"result":result})
    def send(self,msg):
        self.sent.append(msg);p=msg["params"];m=msg["method"]
        if m=="command/exec":
            self.active=(msg["id"],p["processId"])
            if p["processId"].endswith("pty_disconnect"):
                self.delta(b"\x1b[?25hUGIA_TREE:1234,1235,1236\r\n",p["processId"])
            elif p["processId"].endswith(("tree_terminate","tree_timeout")):
                if self.bad=="tree_no_ready":
                    self.delta(b"unexpected fixture text",p["processId"])
                    self.final(91)
                    return
                if self.bad=="tree_crlf":
                    self.delta(b"UGIA_TREE:1234,12",p["processId"])
                    self.delta(b"35,1236\r",p["processId"])
                    self.delta(b"\n",p["processId"])
                else:self.delta(b"UGIA_TREE:1234,1235,1236\n",p["processId"])
                if p["timeoutMs"]==6000:self.final(124)
            elif p.get("tty"):
                ready=(b"UGIA_STREAM_READY\r\n" if p["processId"].endswith("pty_stream")
                       else b"UGIA_PTY_READY:80x24\r\n" if p["processId"].endswith("resize")
                       else b"UGIA_PTY_INTERRUPT_READY\r\n")
                self.delta(b"\x1b[?25h"+ready,p["processId"])
            elif p["streamStdin"]:self.delta(c.READY,p["processId"])
            else:
                self.delta(b"PID:1234\n",p["processId"])
                if p["timeoutMs"]==4000:self.final(124)
        elif m=="command/exec/resize":
            if p["size"]!={"cols":100,"rows":35}:raise AssertionError()
            self.result(msg["id"],{})
        elif m=="command/exec/write":
            if p["processId"].endswith("pty_stream"):
                data=base64.b64decode(p["deltaBase64"])
                assert not p["closeStdin"]
                if data==b"FIRST\r":
                    self.delta(b"UGIA_STREAM_FIRST\r\n",p["processId"])
                    self.result(msg["id"],{})
                elif data==b"SECOND\r":
                    self.delta(b"UGIA_STREAM_SECOND:100x35\r\n",p["processId"])
                    self.final(0)
                    self.result(msg["id"],{})
                else:raise AssertionError("Unexpected fixed input")
                return
            if p["processId"].endswith("pty_resize"):
                assert base64.b64decode(p["deltaBase64"])==b"CHECK\r" and not p["closeStdin"]
                self.delta(b"CHECK\r\n"+(b"UGIA_PTY_SIZE:80x24\r\n" if self.bad=="resize" else b"UGIA_PTY_SIZE:100x35\r\n"),p["processId"])
                self.final(0)
                self.result(msg["id"],{})
                return
            if p["processId"].endswith("pty_interrupt"):
                assert base64.b64decode(p["deltaBase64"])==b"\x03" and not p["closeStdin"]
                self.delta(b"^C"+(b"wrong\r\n" if self.bad=="interrupt" else b"UGIA_PTY_SIGINT\r\n"),p["processId"])
                self.final(42)
                self.result(msg["id"],{})
                return
            if c.INPUT!=base64.b64decode(p["deltaBase64"]) or not p["closeStdin"]:raise AssertionError()
            self.delta(c.ECHO if self.bad!="echo" else b"wrong",p["processId"])
            # Deliberately receive the original exec reply before the write ack.
            self.final(0)
            self.result(msg["id"],{})
        elif m=="command/exec/terminate":
            self.result(msg["id"],{})
            self.final(0 if self.bad=="exit" else 137)
        else:raise AssertionError(m)
    def final(self,code):
        self.result(self.active[0],{"exitCode":code,"stdout":"","stderr":""})
    def disconnect_input(self):self.disconnected=True
    def receive(self,deadline):
        if not self.queue:raise TimeoutError()
        return self.queue.pop(0)

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
    def test_out_of_order_stdin_and_eof(self):
        f=Fake();s=c.Lifecycle(f)
        self.assertTrue(s.stdin_roundtrip(self.root)["eof_verified"])
        self.assertFalse(s.pending);self.assertFalse(s.results)
    def test_terminate_and_timeout(self):
        s=c.Lifecycle(Fake())
        self.assertTrue(s.stop_fixture(self.root,"terminate",lambda pid:False)["fixture_pid_gone"])
        self.assertEqual(s.stop_fixture(self.root,"timeout",lambda pid:False)["exit_code"],124)
    def test_bad_echo_and_exit(self):
        with self.assertRaises(ValueError):c.Lifecycle(Fake("echo")).stdin_roundtrip(self.root)
        with self.assertRaises(ValueError):c.Lifecycle(Fake("exit")).stop_fixture(self.root,"terminate",lambda pid:False)
    def test_windows_fixture_policy_separate(self):
        f=Fake();s=c.Lifecycle(f,windows_fixture=True);s.stdin_roundtrip(self.root)
        self.assertEqual(f.sent[0]["params"]["sandboxPolicy"],{"type":"dangerFullAccess"})
        f=Fake();s=c.Lifecycle(f);s.stdin_roundtrip(self.root)
        self.assertEqual(f.sent[0]["params"]["sandboxPolicy"],c.EXTERNAL_POLICY)
    def test_unexpected_response(self):
        f=Fake();f.result(99,{})
        with self.assertRaises(ValueError):c.Lifecycle(f).pump()
    def test_cleanup_retries_transient_lock(self):
        target=self.root/"fixture";target.mkdir()
        remover=Mock(side_effect=[PermissionError("locked"),None])
        def remove(path):
            remover(path)
            shutil.rmtree(path)
        sleep=Mock()
        self.assertTrue(c.remove_fixture(target,remove,sleep))
        self.assertEqual(remover.call_count,2)
        sleep.assert_called_once_with(.2)
        self.assertFalse(target.exists())
    def test_persistent_lock_is_failure(self):
        target=self.root/"fixture";target.mkdir()
        remove=Mock(side_effect=PermissionError("locked"))
        self.assertFalse(c.remove_fixture(target,remove,lambda _:None))
        self.assertEqual(remove.call_count,6)
        self.assertTrue(target.exists())
    def test_pty_resize_and_child_evidence(self):
        f=Fake();s=c.Lifecycle(f)
        self.assertTrue(s.pty_resize(self.root)["child_observed_resize"])
        self.assertEqual(f.sent[0]["params"]["size"],{"cols":80,"rows":24})
        self.assertTrue(f.sent[0]["params"]["tty"])
        self.assertEqual(f.sent[1]["method"],"command/exec/resize")
        with self.assertRaises(ValueError):c.Lifecycle(Fake("resize")).pty_resize(self.root)
    def test_pty_ctrl_c_requires_handler_evidence(self):
        s=c.Lifecycle(Fake())
        self.assertTrue(s.pty_interrupt(self.root)["signal_handler_observed"])
        with self.assertRaises(ValueError):c.Lifecycle(Fake("interrupt")).pty_interrupt(self.root)
    def test_terminal_marker_control_sequences(self):
        self.assertTrue(c.marker(b"\x1b[?25hUGIA_PTY_SIGINT\r\n",b"UGIA_PTY_SIGINT"))
        self.assertFalse(c.marker(b"UGIA_PTY_SIGINT",b"UGIA_PTY_SIGINT"))
    def test_tree_terminate_and_timeout(self):
        for kind in ("tree_terminate","tree_timeout"):
            observed=[]
            def state(pid):
                observed.append(pid)
                return "running" if len(observed)<=3 else "gone"
            f=Fake();s=c.Lifecycle(f)
            result=s.stop_tree(self.root,kind,state)
            self.assertTrue(result["all_inactive"])
            self.assertTrue(result["all_reaped"])
            self.assertEqual(observed[:3],[1234,1235,1236])
            self.assertEqual(f.sent[0]["params"]["command"][-2:],[c.TREE_CHILD,c.TREE_GRANDCHILD])
    def test_tree_zombie_is_not_reaped(self):
        seen=[]
        def state(pid):
            seen.append(pid)
            return "running" if len(seen)<=3 else ("zombie" if pid==1236 else "gone")
        r=c.Lifecycle(Fake()).stop_tree(self.root,"tree_terminate",state)
        self.assertTrue(r["all_inactive"])
        self.assertFalse(r["all_reaped"])
        self.assertEqual(r["final_states"]["grandchild"],"zombie")
    def test_tree_duplicate_identity_rejected(self):
        with self.assertRaises(ValueError):c.tree_pids(b"UGIA_TREE:1234,1234,1236\n")
        self.assertIsNone(c.tree_pids(b"UGIA_TREE:1234,1235"))
    def test_tree_requires_initial_activity(self):
        with self.assertRaises(ValueError):c.Lifecycle(Fake()).stop_tree(self.root,"tree_terminate",lambda pid:"gone")
    def test_tree_crlf_and_fragmented_output(self):
        for suffix in (b"\n",b"\r\n"):
            self.assertEqual(c.tree_pids(b"UGIA_TREE:1234,1235,1236"+suffix),(1234,1235,1236))
        self.assertIsNone(c.tree_pids(b"UGIA_TREE:1234,1235,1236\r"))
        self.assertIsNone(c.tree_pids(b"UGIA_TREE:1234,1235,1236\nextra"))
        seen=[]
        def state(pid):
            seen.append(pid)
            return "running" if len(seen)<=3 else "gone"
        r=c.Lifecycle(Fake("tree_crlf")).stop_tree(self.root,"tree_terminate",state)
        self.assertTrue(r["all_inactive"])
        self.assertEqual(seen[:3],[1234,1235,1236])
    def test_tree_fixture_source_compiles(self):
        for script in (c.TREE_SCRIPT,c.TREE_CHILD,c.TREE_GRANDCHILD):
            compile(script,"<fixed fixture>","exec")
        self.assertIn("sys.stdout.buffer.write",c.TREE_CHILD)
    def test_early_exit_diagnostics_no_raw_payload(self):
        with self.assertRaises(ValueError) as err:
            c.Lifecycle(Fake("tree_no_ready")).stop_tree(self.root,"tree_terminate",lambda pid:"running")
        msg=str(err.exception)
        self.assertIn("exit=91",msg)
        self.assertIn("stdout_bytes=23",msg)
        self.assertIn("tree_marker_prefix=False",msg)
        self.assertNotIn("unexpected fixture text",msg)
    def test_incremental_channel(self):
        r=c.Lifecycle(Fake()).incremental_pty(self.root)
        self.assertEqual(r["live_roundtrips"],2)
        self.assertTrue(r["exact_byte_delivery"])
        self.assertEqual(r["output_frames"],3)
    def test_explicit_channel_close(self):
        f=Fake()
        r=c.Lifecycle(f).channel_close(self.root)
        self.assertTrue(r["idempotent_close"])
        self.assertEqual(sum(m["method"]=="command/exec/terminate" for m in f.sent),1)
    def test_channel_input_limits_and_owner(self):
        f=Fake();s=c.Lifecycle(f)
        ident=s.begin(self.root,"pty_stream",15000)
        ch=c.PtyChannel(s,ident)
        for data in ("not bytes",b"",b"x"*4097):
            with self.assertRaises(ValueError):ch.write(data)
        for cols,rows in ((0,24),(80,101),(True,24)):
            with self.assertRaises(ValueError):ch.resize(cols,rows)
        with unittest.mock.patch("codex_pty_channel.threading.get_ident",return_value=-1):
            with self.assertRaises(ValueError):ch.read()
        ch.close()
        with self.assertRaises(ValueError):ch.write(b"x")
    def test_channel_bounded_frames(self):
        f=Fake();s=c.Lifecycle(f)
        ident=s.begin(self.root,"pty_stream",15000)
        ch=c.PtyChannel(s,ident)
        s.output["stdout"].extend(b"x"*9000)
        self.assertEqual(len(base64.b64decode(ch.read(0)["stdout"])),4096)
        self.assertEqual(len(base64.b64decode(ch.read(0)["stdout"])),4096)
        self.assertEqual(len(base64.b64decode(ch.read(0)["stdout"])),808)
        self.assertEqual(ch.read(0)["stdout"],"")
        ch.close()
    def test_pty_disconnect_observes_tree_before_cleanup(self):
        f=Fake();s=c.Lifecycle(f)
        seen=[]
        def state(pid):
            seen.append((pid,f.disconnected))
            return "gone" if f.disconnected else "running"
        r=s.disconnect_tree(self.root,state)
        self.assertTrue(r["all_inactive"])
        self.assertTrue(r["all_reaped"])
        self.assertFalse(r["terminate_rpc_sent"])
        self.assertFalse(r["fallback_cleanup_used_for_observation"])
        self.assertEqual(seen[:3],[(1234,False),(1235,False),(1236,False)])
        self.assertTrue(f.disconnected)
        self.assertTrue(f.sent[0]["params"]["tty"])
        self.assertEqual([m["method"] for m in f.sent],["command/exec"])
    def test_disconnect_rejects_lingering_descendant(self):
        f=Fake();s=c.Lifecycle(f)
        now=[0.0]
        def state(pid):
            return "running" if not f.disconnected or pid==1236 else "gone"
        def sleep(seconds):now[0]+=seconds
        with self.assertRaisesRegex(ValueError,"not inactive"):
            s.disconnect_tree(self.root,state,lambda:now[0],sleep)
        self.assertTrue(f.disconnected)
        self.assertEqual([m["method"] for m in f.sent],["command/exec"])
    def test_disconnect_requires_initial_process_evidence(self):
        f=Fake()
        with self.assertRaisesRegex(ValueError,"not active"):
            c.Lifecycle(f).disconnect_tree(self.root,lambda pid:"gone")
        self.assertFalse(f.disconnected)
    def test_pty_tree_marker_strict(self):
        self.assertEqual(c.pty_tree_pids(b"\x1b[?25hUGIA_TREE:1234,1235,1236\r\n"),(1234,1235,1236))
        self.assertIsNone(c.pty_tree_pids(b"UGIA_TREE:1234,1235,1236"))
        with self.assertRaises(ValueError):
            c.pty_tree_pids(b"UGIA_TREE:1234,1235,1236\nUGIA_TREE:1234,1235,1236\n")
    def test_unknown_fixture(self):
        with self.assertRaises(ValueError):c.Lifecycle(Fake()).begin(self.root,"arbitrary",1000)
if __name__=="__main__":unittest.main()
