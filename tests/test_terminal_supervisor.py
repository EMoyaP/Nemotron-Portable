import threading
import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock
from terminal_session import TerminalSession
from terminal_supervisor import TerminalSupervisor

class SupervisorTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.channel=Mock()
        self.channel.close.return_value=1
        self.channel.read.return_value={"finished":False,"exit_code":None}
        self.owner=[]
    def start(self,idle=.3,max_seconds=4):
        def factory():
            self.owner.append(threading.get_ident())
            return TerminalSession.open(lambda _:self.root,"project",lambda p:True,
                lambda p:self.channel,consent=True,idle_seconds=idle,max_seconds=max_seconds)
        s=TerminalSupervisor(factory)
        self.addCleanup(s.shutdown)
        return s,s.credential()
    def test_expiry_without_client_tick(self):
        s,token=self.start()
        self.assertNotEqual(self.owner[0],threading.get_ident())
        r=s.wait(3)
        self.assertEqual(r["state"],"expired")
        self.assertFalse(r["worker_failed"])
        self.channel.close.assert_called_once()
        with self.assertRaises(ValueError):s.request("write","project",token,b"x")
    def test_owner_handles_typed_operations(self):
        s,token=self.start(idle=2)
        ids=[]
        self.channel.write.side_effect=lambda data:ids.append(threading.get_ident())
        s.request("write","project",token,b"ok")
        self.assertEqual(ids,self.owner)
        s.request("resize","project",token,80,24)
        self.channel.resize.assert_called_once_with(80,24)
        s.request("heartbeat","project",token)
        self.assertEqual(s.request("close","project",token),"closed")
        self.assertEqual(s.wait()["state"],"closed")
    def test_wrong_workspace_and_raw_rpc_rejected(self):
        s,token=self.start(idle=2)
        for op,workspace,key,args in (("write","other",token,(b"x",)),
                ("write","project","bad",(b"x",)),("command/exec","project",token,()),
                ("write","project",token,(b"x"*4097,))):
            with self.assertRaises(ValueError):s.request(op,workspace,key,*args)
        self.channel.write.assert_not_called()
        s.request("write","project",token,b"ok")
    def test_startup_error_is_not_a_credential(self):
        def fail():raise OSError("private")
        s=TerminalSupervisor(fail)
        self.addCleanup(s.shutdown)
        with self.assertRaisesRegex(ValueError,"initialization failed"):s.credential()
        self.assertTrue(s.wait()["worker_failed"])
    def test_cleanup_error_reported(self):
        self.channel.close.side_effect=OSError("private")
        s,token=self.start()
        r=s.wait(3)
        self.assertEqual(r["state"],"cleanup_failed")
        self.assertTrue(r["worker_failed"])
    def test_timed_out_inflight_write_not_replayed(self):
        entered=threading.Event()
        release=threading.Event()
        def write(data):
            entered.set()
            release.wait(2)
        self.channel.write.side_effect=write
        s,token=self.start(idle=3)
        try:
            with self.assertRaisesRegex(ValueError,"do not retry"):
                s.request("write","project",token,b"x",timeout=.3)
            self.assertTrue(entered.is_set())
        finally:release.set()
        self.assertEqual(s.wait(3)["state"],"closed")
        self.channel.write.assert_called_once_with(b"x")
if __name__=="__main__":unittest.main()
