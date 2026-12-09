"""Fixed native process-lifecycle fixtures, Linux container or disposable Windows CI only.
Not a production terminal, sandbox attestation, arbitrary-command API or model tool.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time

from codex_appserver_probe import Stdio, config_text, KEY_ENV
from codex_sandbox_probe import clean_env, verify_binary
from codex_native_ci import digest, RELEASE, RELEASE_SOURCE, KEY
from codex_native_tools_ci import ToolsSession, EXTERNAL_POLICY
from codex_pty_channel import PtyChannel
from terminal_session import TerminalSession
from terminal_supervisor import TerminalSupervisor

WINDOWS_SHA="ce1945eb440b5481ed1233ebaf32b7056ee7e4e452fa62ffe1cbfb26103cdee0"
READY=b"READY\n"
INPUT=b"UGIA_STDIN\n"
ECHO=b"ECHO:"+INPUT
INPUT_SCRIPT="import sys;sys.stdout.buffer.write(b'READY\\n');sys.stdout.buffer.flush();data=sys.stdin.buffer.read(256);sys.stdout.buffer.write(b'ECHO:'+data);sys.stdout.buffer.flush()"
WAIT_SCRIPT="import os,sys,time;sys.stdout.buffer.write(('PID:'+str(os.getpid())+'\\n').encode());sys.stdout.buffer.flush();time.sleep(30);sys.stdout.buffer.write(b'UNEXPECTED_COMPLETION\\n');sys.stdout.buffer.flush()"

PTY_SIZE_SCRIPT="""import os,sys,time
def dimensions():
    s=os.get_terminal_size(sys.stdout.fileno())
    return f'{s.columns}x{s.lines}'
if not (sys.stdin.isatty() and sys.stdout.isatty()):
    raise SystemExit(90)
print('UGIA_PTY_READY:'+dimensions(),flush=True)
if sys.stdin.readline().strip()!='CHECK':
    raise SystemExit(91)
deadline=time.monotonic()+3
while dimensions()!='100x35' and time.monotonic()<deadline:
    time.sleep(.025)
print('UGIA_PTY_SIZE:'+dimensions(),flush=True)
raise SystemExit(0 if dimensions()=='100x35' else 92)
"""
PTY_INTERRUPT_SCRIPT="""import signal,sys,time
if not (sys.stdin.isatty() and sys.stdout.isatty()):
    raise SystemExit(90)
def interrupted(signum,frame):
    print('UGIA_PTY_SIGINT',flush=True)
    raise SystemExit(42)
signal.signal(signal.SIGINT,interrupted)
print('UGIA_PTY_INTERRUPT_READY',flush=True)
while True:
    time.sleep(.05)
"""
PTY_STREAM_SCRIPT="""import os,sys,time
if not (sys.stdin.isatty() and sys.stdout.isatty()):
    raise SystemExit(90)
print('UGIA_STREAM_READY',flush=True)
if sys.stdin.readline().strip()!='FIRST':
    raise SystemExit(91)
print('UGIA_STREAM_FIRST',flush=True)
if sys.stdin.readline().strip()!='SECOND':
    raise SystemExit(92)
deadline=time.monotonic()+3
def size():
    s=os.get_terminal_size(sys.stdout.fileno())
    return f'{s.columns}x{s.lines}'
while size()!='100x35' and time.monotonic()<deadline:
    time.sleep(.025)
print('UGIA_STREAM_SECOND:'+size(),flush=True)
raise SystemExit(0 if size()=='100x35' else 93)
"""
# Fixed three-generation process fixture. All processes self-expire even if
# upstream cancellation fails. No detached process flags or external commands.
TREE_GRANDCHILD="import time;time.sleep(25)"
TREE_CHILD="""import os,subprocess,sys,time
grandchild=subprocess.Popen([sys.executable,'-I','-S','-B','-c',sys.argv[2]],
    stdin=subprocess.DEVNULL)
sys.stdout.buffer.write(('UGIA_TREE:'+sys.argv[1]+','+str(os.getpid())+','+str(grandchild.pid)+'\\n').encode('ascii'))
sys.stdout.buffer.flush()
try:
    time.sleep(25)
finally:
    if grandchild.poll() is None:grandchild.terminate()
    grandchild.wait(timeout=3)
"""
TREE_SCRIPT="""import os,subprocess,sys,time
child=subprocess.Popen([sys.executable,'-I','-S','-B','-c',sys.argv[1],
    str(os.getpid()),sys.argv[2]],stdin=subprocess.DEVNULL)
try:
    time.sleep(25)
finally:
    if child.poll() is None:child.terminate()
    child.wait(timeout=3)
"""
TREE_MARKER=re.compile(rb"UGIA_TREE:([1-9][0-9]{0,9}),([1-9][0-9]{0,9}),([1-9][0-9]{0,9})\r?\n")
def tree_pids(data):
    match=TREE_MARKER.fullmatch(bytes(data))
    if not match:return None
    pids=tuple(int(x) for x in match.groups())
    if len(set(pids))!=3 or any(p<=1 for p in pids):
        raise ValueError("Invalid fixture process identities.")
    return pids

# PTYs can emit CRLF and terminal control sequences (especially ConPTY).
# Inspect only the fixed, newline-terminated application markers, never echo.
CSI=re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
OSC=re.compile(rb"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
def marker(data,value):
    text=CSI.sub(b"",OSC.sub(b"",bytes(data))).replace(b"\r",b"")
    return value+b"\n" in text

def pty_tree_pids(data):
    """Find exactly one complete PID marker in the fixed ConPTY/PTY output."""
    clean=CSI.sub(b"",OSC.sub(b"",bytes(data))).replace(b"\r\n",b"\n")
    matches=[line+b"\n" for line in clean.split(b"\n")[:-1]
             if line.startswith(b"UGIA_TREE:")]
    if len(matches)>1:raise ValueError("Duplicate PTY tree identity marker.")
    return tree_pids(matches[0]) if matches else None

class Lifecycle(ToolsSession):
    """Client-side RPC correlation; execution and process control stay upstream."""
    def __init__(self,transport,seconds=120,windows_fixture=False):
        super().__init__(transport,seconds)
        self.pending={}
        self.results={}
        # Only the fixed, trusted Windows CI commands use the ordinary user
        # token; never hand this setting to an agent or browser endpoint.
        self.policy={"type":"dangerFullAccess"} if windows_fixture else dict(EXTERNAL_POLICY)
    def submit(self,method,params):
        if len(self.pending)>=2:raise ValueError("Too many outstanding fixture requests.")
        self.serial+=1
        ident=self.serial
        self.pending[ident]=method
        self.transport.send({"id":ident,"method":method,"params":params})
        return ident
    def pump(self):
        msg=self.transport.receive(self.deadline)
        if "method" in msg:
            self.notification(msg)
            return
        ident=msg.get("id")
        if type(ident) is not int or ident not in self.pending:
            raise ValueError("Unexpected or duplicate RPC response.")
        method=self.pending.pop(ident)
        if "error" in msg or not isinstance(msg.get("result"),dict):
            raise ValueError("RPC rejected or invalid result: "+method)
        self.results[ident]=msg["result"]
    def collect(self,ident):
        if ident not in self.pending and ident not in self.results:raise ValueError("Unknown request.")
        while ident not in self.results:self.pump()
        return self.results.pop(ident)
    def request(self,method,params):
        return self.collect(self.submit(method,params))
    def begin(self,workspace,kind,timeout):
        if self.process is not None or self.pending or self.results:raise ValueError("Fixture process already active.")
        if kind not in {"stdin","terminate","timeout","pty_resize","pty_interrupt","pty_stream","tree_terminate","tree_timeout","pty_disconnect"}:raise ValueError("Unknown fixed fixture.")
        self.process="ugia-lifecycle-"+kind
        self.output={"stdout":bytearray(),"stderr":bytearray()};self.deltas=0
        script={"stdin":INPUT_SCRIPT,"terminate":WAIT_SCRIPT,"timeout":WAIT_SCRIPT,
                "pty_resize":PTY_SIZE_SCRIPT,"pty_interrupt":PTY_INTERRUPT_SCRIPT,"pty_stream":PTY_STREAM_SCRIPT,
                "tree_terminate":TREE_SCRIPT,"tree_timeout":TREE_SCRIPT,"pty_disconnect":TREE_SCRIPT}[kind]
        body={"command":[str(Path(sys.executable).resolve()),"-I","-S","-B","-c",script],
              "cwd":str(workspace),"sandboxPolicy":dict(self.policy),
              "env":{KEY_ENV:None},"timeoutMs":timeout,"outputBytesCap":16384,
              "processId":self.process,"streamStdoutStderr":True,"streamStdin":kind=="stdin"}
        if kind.startswith("tree_") or kind=="pty_disconnect":body["command"].extend([TREE_CHILD,TREE_GRANDCHILD])
        if kind.startswith("pty_"):
            body.update({"tty":True,"streamStdin":True,"size":{"cols":80,"rows":24}})
        return self.submit("command/exec",body)
    def wait_ready(self,ident,predicate):
        while not predicate(bytes(self.output["stdout"])):
            if ident in self.results:
                r=self.results[ident]
                code=r.get("exitCode")
                code=code if type(code) is int else "unknown"
                # Fixed diagnostics only: never copy arbitrary process output.
                stdout=bytes(self.output["stdout"])
                stderr=bytes(self.output["stderr"])
                crlf=b"\r\n" in stdout
                tree_prefix=stdout.startswith(b"UGIA_TREE:")
                raise ValueError(f"Fixture exited before readiness: exit={code}, stdout_bytes={len(stdout)}, "
                                 f"stderr_bytes={len(stderr)}, CRLF={crlf}, tree_marker_prefix={tree_prefix}.")
            self.pump()
    def finish(self,ident):
        result=self.collect(ident)
        self.process=None
        if type(result.get("exitCode")) is not int or result.get("stdout")!="" or result.get("stderr")!="":
            raise ValueError("Invalid streamed final result.")
        return result["exitCode"]
    def stdin_roundtrip(self,workspace):
        ident=self.begin(workspace,"stdin",15000)
        self.wait_ready(ident,lambda b:b==READY)
        self.request("command/exec/write",{"processId":self.process,
                     "deltaBase64":base64.b64encode(INPUT).decode("ascii"),"closeStdin":True})
        code=self.finish(ident)
        if code!=0 or bytes(self.output["stdout"])!=READY+ECHO or self.output["stderr"]:
            raise ValueError("Native stdin/EOF roundtrip mismatch.")
        return {"exit_code":code,"stdin_bytes":len(INPUT),"eof_verified":True}
    def pty_resize(self,workspace):
        ident=self.begin(workspace,"pty_resize",15000)
        self.wait_ready(ident,lambda b:marker(b,b"UGIA_PTY_READY:80x24"))
        self.request("command/exec/resize",{"processId":self.process,"size":{"cols":100,"rows":35}})
        self.request("command/exec/write",{"processId":self.process,
                     "deltaBase64":base64.b64encode(b"CHECK\r").decode("ascii"),"closeStdin":False})
        code=self.finish(ident)
        if code!=0 or not marker(self.output["stdout"],b"UGIA_PTY_SIZE:100x35") or self.output["stderr"]:
            raise ValueError("PTY resize not observed by child.")
        return {"exit_code":code,"initial_cols":80,"initial_rows":24,
                "final_cols":100,"final_rows":35,"child_observed_resize":True}
    def pty_interrupt(self,workspace):
        start=time.monotonic()
        ident=self.begin(workspace,"pty_interrupt",15000)
        self.wait_ready(ident,lambda b:marker(b,b"UGIA_PTY_INTERRUPT_READY"))
        self.request("command/exec/write",{"processId":self.process,
                     "deltaBase64":base64.b64encode(b"\x03").decode("ascii"),"closeStdin":False})
        code=self.finish(ident)
        elapsed=time.monotonic()-start
        if code!=42 or not marker(self.output["stdout"],b"UGIA_PTY_SIGINT") or self.output["stderr"] or elapsed>=12:
            raise ValueError("PTY Ctrl+C did not reach child SIGINT handler.")
        return {"exit_code":code,"signal_handler_observed":True,"seconds":round(elapsed,3)}
    def incremental_pty(self,workspace):
        ident=self.begin(workspace,"pty_stream",15000)
        channel=PtyChannel(self,ident)
        stdout=bytearray();stderr=bytearray();frames=0;last_sequence=-1
        def receive_until(predicate):
            nonlocal frames,last_sequence
            while not predicate():
                frame=channel.read(.25)
                if frame["sequence"]!=last_sequence+1:raise ValueError("PTY frame sequence mismatch.")
                last_sequence=frame["sequence"]
                stdout.extend(base64.b64decode(frame["stdout"],validate=True))
                stderr.extend(base64.b64decode(frame["stderr"],validate=True))
                if frame["stdout"] or frame["stderr"]:frames+=1
                if frame["finished"] and not predicate():
                    raise ValueError("PTY exited before expected incremental evidence.")
        receive_until(lambda:marker(stdout,b"UGIA_STREAM_READY"))
        if channel.finished:raise ValueError("PTY finished before input.")
        channel.write(b"FIRST\r")
        receive_until(lambda:marker(stdout,b"UGIA_STREAM_FIRST"))
        if channel.finished:raise ValueError("PTY did not remain interactive.")
        channel.resize(100,35)
        channel.write(b"SECOND\r")
        receive_until(lambda:channel.finished and not channel._has_data())
        if channel.exit_code!=0 or stderr or not marker(stdout,b"UGIA_STREAM_SECOND:100x35"):
            raise ValueError("Incremental PTY final result mismatch.")
        if stdout!=self.output["stdout"] or frames<3:
            raise ValueError("PTY incremental delivery missing or duplicated bytes.")
        return {"exit_code":0,"live_roundtrips":2,"output_frames":frames,
                "exact_byte_delivery":True,"child_observed_resize":True}
    def channel_close(self,workspace):
        ident=self.begin(workspace,"pty_interrupt",15000)
        channel=PtyChannel(self,ident)
        out=bytearray()
        while not marker(out,b"UGIA_PTY_INTERRUPT_READY"):
            frame=channel.read(.25)
            out.extend(base64.b64decode(frame["stdout"],validate=True))
            if frame["finished"]:raise ValueError("PTY exited before explicit close.")
        code=channel.close()
        if code==0 or not channel.finished or channel.close()!=code:
            raise ValueError("Native channel close not confirmed.")
        return {"exit_code":code,"close_confirmed":True,"idempotent_close":True}
    def leased_pty_tree(self,workspace,state=None):
        """Fixed PTY tree, synthetic local consent, actual native lease cleanup."""
        if state is None:state=pid_state
        def factory(project):
            return PtyChannel(self,self.begin(project,"pty_disconnect",15000))
        # The CI operator approves fixed commands only; no native dialog claimed.
        lease=TerminalSession.open(lambda ident:workspace,"ci-fixture",
            lambda project:project==workspace,factory,consent=True,
            idle_seconds=2,max_seconds=12)
        token=lease.credential()
        output=bytearray()
        while pty_tree_pids(output) is None:
            frame=lease.read("ci-fixture",token,.1)
            output.extend(base64.b64decode(frame["stdout"],validate=True))
            if frame["finished"] or lease.state!="active":
                raise ValueError("PTY lease fixture exited before readiness.")
            lease.heartbeat("ci-fixture",token)
        pids=pty_tree_pids(output)
        if any(state(pid)!="running" for pid in pids):
            raise ValueError("PTY lease fixture not active.")
        try:
            lease.heartbeat("other-workspace",token)
        except ValueError:pass
        else:raise ValueError("Cross-workspace lease accepted.")
        # No browser heartbeat now. Drive expiry from the trusted owner
        # without sending additional commands or waiting for native timeout.
        start=time.monotonic()
        while lease.state=="active" and time.monotonic()-start<5:
            lease.expire()
            if lease.state=="active":time.sleep(.025)
        if lease.state!="expired" or lease.exit_code==0:
            raise ValueError("PTY lease expiry not confirmed.")
        deadline=time.monotonic()+3
        states=[state(pid) for pid in pids]
        while "running" in states and time.monotonic()<deadline:
            time.sleep(.025)
            states=[state(pid) for pid in pids]
        if any(s not in {"gone","zombie"} for s in states):
            raise ValueError("Expired terminal lease left active descendants.")
        try:
            lease.write("ci-fixture",token,b"x")
        except ValueError:pass
        else:raise ValueError("Expired terminal credential accepted.")
        return {"processes_observed":3,"all_inactive":True,
                "all_reaped":all(s=="gone" for s in states),
                "cross_workspace_denied":True,"expired_credential_denied":True,
                "state":lease.state,"exit_code":lease.exit_code,
                "seconds":round(time.monotonic()-start,3)}
    def supervised_pty_tree(self,workspace):
        """Actual native process tree; worker owns all RPCs until joined."""
        def open_session():
            return TerminalSession.open(lambda ident:workspace,"ci-supervised",
                lambda project:project==workspace,
                lambda project:PtyChannel(self,self.begin(project,"pty_disconnect",15000)),
                consent=True,idle_seconds=2,max_seconds=12)
        supervisor=TerminalSupervisor(open_session)
        output=bytearray()
        try:
            token=supervisor.credential(timeout=5)
            start=time.monotonic()
            while pty_tree_pids(output) is None:
                if time.monotonic()-start>=5:raise ValueError("Supervised PTY readiness deadline.")
                frame=supervisor.request("read","ci-supervised",token,.1)
                output.extend(base64.b64decode(frame["stdout"],validate=True))
                if frame["finished"]:raise ValueError("Supervised PTY exited early.")
                supervisor.request("heartbeat","ci-supervised",token)
            pids=pty_tree_pids(output)
            if any(pid_state(pid)!="running" for pid in pids):
                raise ValueError("Supervised PTY descendants not active.")
            # Client stops entirely. Worker must expire without a caller tick,
            # read, close, heartbeat or timeout from the native command.
            start=time.monotonic()
            result=supervisor.wait(timeout=5)
            elapsed=time.monotonic()-start
            if result["state"]!="expired" or result["worker_failed"] or result["exit_code"]==0 or elapsed>=5:
                raise ValueError("Automatic PTY lease expiry not confirmed.")
            deadline=time.monotonic()+3
            states=[pid_state(pid) for pid in pids]
            while "running" in states and time.monotonic()<deadline:
                time.sleep(.025)
                states=[pid_state(pid) for pid in pids]
            if any(s not in {"gone","zombie"} for s in states):
                raise ValueError("Automatic expiry left active PTY descendants.")
            try:supervisor.request("write","ci-supervised",token,b"x")
            except ValueError:pass
            else:raise ValueError("Expired supervisor accepted input.")
            return {"processes_observed":3,"all_inactive":True,
                    "all_reaped":all(s=="gone" for s in states),
                    "automatic_expiry":True,"worker_joined":True,
                    "expired_input_denied":True,"seconds":round(elapsed,3)}
        finally:supervisor.shutdown(timeout=5)
    def disconnect_tree(self,workspace,state=None,clock=time.monotonic,sleep=time.sleep):
        """Observe actual PTY descendants after client EOF, before fallback cleanup.

        Last check on this transport. No terminate RPC, input or reconnect.
        """
        if state is None:state=pid_state
        started=clock()
        ident=self.begin(workspace,"pty_disconnect",15000)
        self.wait_ready(ident,lambda b:pty_tree_pids(b) is not None)
        pids=pty_tree_pids(self.output["stdout"])
        if any(state(pid)!="running" for pid in pids):
            raise ValueError("PTY disconnect fixture not active before client EOF.")
        # Ensure the observation window ends before the native command timeout.
        if clock()-started>=5:raise ValueError("PTY startup exceeded disconnect fixture budget.")
        self.transport.disconnect_input()
        disconnected=clock()
        deadline=disconnected+5
        states=[state(pid) for pid in pids]
        while "running" in states and clock()<deadline:
            sleep(.025)
            states=[state(pid) for pid in pids]
        elapsed=clock()-disconnected
        if elapsed>=5 or any(s not in {"gone","zombie"} for s in states):
            raise ValueError("PTY descendants not inactive within client EOF bound.")
        return {"processes_observed":3,"all_inactive":True,
                "all_reaped":all(s=="gone" for s in states),
                "seconds":round(elapsed,3),"client_eof":True,
                "terminate_rpc_sent":False,"fallback_cleanup_used_for_observation":False,
                "final_states":dict(zip(("parent","child","grandchild"),states))}
    def stop_tree(self,workspace,kind,state=None):
        if kind not in {"tree_terminate","tree_timeout"}:raise ValueError("Invalid tree fixture.")
        if state is None:state=pid_state
        start=time.monotonic()
        ident=self.begin(workspace,kind,6000 if kind=="tree_timeout" else 15000)
        self.wait_ready(ident,lambda b:tree_pids(b) is not None)
        pids=tree_pids(self.output["stdout"])
        if any(state(pid)!="running" for pid in pids):
            raise ValueError("Cannot verify all three fixture processes are active before stop.")
        if kind=="tree_terminate":
            self.request("command/exec/terminate",{"processId":self.process})
        code=self.finish(ident)
        elapsed=time.monotonic()-start
        if code==0 or elapsed>=12 or tree_pids(self.output["stdout"])!=pids or self.output["stderr"]:
            raise ValueError("Unexpected process-tree final result.")
        deadline=time.monotonic()+3
        states=[state(pid) for pid in pids]
        while "running" in states and time.monotonic()<deadline:
            time.sleep(.025)
            states=[state(pid) for pid in pids]
        if any(s not in {"gone","zombie"} for s in states):
            raise ValueError("A fixture descendant remains active after native stop.")
        # Linux containers may retain an already exited orphan as a zombie if
        # their PID 1 has not reaped it. Report that separately, never as reaped.
        return {"exit_code":code,"seconds":round(elapsed,3),"processes_observed":3,
                "all_inactive":True,"all_reaped":all(s=="gone" for s in states),
                "final_states":dict(zip(("parent","child","grandchild"),states))}
    def stop_fixture(self,workspace,kind,alive=None):
        if kind not in {"terminate","timeout"}:raise ValueError("Invalid stop fixture.")
        start=time.monotonic()
        ident=self.begin(workspace,kind,4000 if kind=="timeout" else 15000)
        self.wait_ready(ident,lambda b:bool(re.fullmatch(rb"PID:[1-9][0-9]{0,9}\n",b)))
        pid=int(bytes(self.output["stdout"]).split(b":")[1])
        if kind=="terminate":
            self.request("command/exec/terminate",{"processId":self.process})
        code=self.finish(ident)
        elapsed=time.monotonic()-start
        if code==0 or b"UNEXPECTED_COMPLETION" in self.output["stdout"] or self.output["stderr"]:
            raise ValueError("Fixture process did not stop as expected.")
        if elapsed>=12:raise ValueError("Stop exceeded acceptance bound.")
        if alive is None:alive=pid_alive
        until=time.monotonic()+2
        while alive(pid) and time.monotonic()<until:time.sleep(.02)
        if alive(pid):raise ValueError("Fixture PID still active after final response.")
        return {"exit_code":code,"seconds":round(elapsed,3),"fixture_pid_gone":True}

def pid_alive(pid):
    if os.name=="nt":
        import ctypes
        from ctypes import wintypes
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
        k.OpenProcess.restype=wintypes.HANDLE
        k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        k.WaitForSingleObject.restype=wintypes.DWORD
        k.CloseHandle.argtypes=[wintypes.HANDLE]
        k.CloseHandle.restype=wintypes.BOOL
        h=k.OpenProcess(0x00100000,False,pid) # SYNCHRONIZE, observation only
        if not h:
            if ctypes.get_last_error()==87:return False
            raise OSError("Unable to observe Windows fixture process.")
        try:
            status=k.WaitForSingleObject(h,0)
            if status==0:return False
            if status==258:return True
            raise OSError("Unable to observe Windows process state.")
        finally:k.CloseHandle(h)
    try:os.kill(pid,0)
    except ProcessLookupError:return False
    except PermissionError:return True
    return True

def pid_state(pid):
    if sys.platform=="linux":
        try:
            # comm can contain spaces and parentheses; state follows final ')'.
            data=Path("/proc")/str(pid)/"stat"
            fields=data.read_text(encoding="utf-8").rsplit(")",1)[1].split()
            if not fields:raise ValueError("Invalid proc stat.")
            return "zombie" if fields[0]=="Z" else "running"
        except (FileNotFoundError,ProcessLookupError):
            return "gone"
    return "running" if pid_alive(pid) else "gone"

def remove_fixture(root,remove=shutil.rmtree,sleep=time.sleep):
    """Retry transient Windows file locks, never report an incomplete cleanup as success."""
    for attempt in range(6):
        try:
            remove(root)
            return True
        except FileNotFoundError:
            if not root.exists():return True
        except OSError:
            pass
        if attempt<5:sleep(.2*(attempt+1))
    return not root.exists()

def run(binary,windows_fixture=False):
    if (sys.platform=="win32")!=windows_fixture or sys.platform not in {"win32","linux"}:
        raise ValueError("Use Linux isolated CI or explicit Windows trusted fixed fixture.")
    exe=Path(binary).resolve();sha=digest(exe)
    verify_binary(exe,WINDOWS_SHA if windows_fixture else sha)
    report={"schema":1,"release":RELEASE,"release_source":RELEASE_SOURCE,
            "binary_sha256":sha,"platform":sys.platform,
            "scope":"windows_ci_trusted_fixed_commands_no_native_sandbox" if windows_fixture else "linux_external_container_fixed_fixture",
            "checks":[],"status":"failed","cleanup_confirmed":False,
            "native_host_sandbox_validated":False,"production_enabled":False,"real_model_inference":False}
    root=Path(tempfile.mkdtemp(prefix="ugia-lifecycle-")).resolve()
    report["directory_removed"]=False
    report["process_cleanup_confirmed"]=False
    transport=None;stage="setup"
    try:
        home=root/"codex-home";home.mkdir()
        workspace=root/"workspace";workspace.mkdir()
        (home/"config.toml").write_text(config_text(8080,8192),encoding="utf-8")
        env=clean_env(home);env[KEY_ENV]=KEY
        stage="startup"
        try:
            transport=Stdio([str(exe),"app-server","--listen","stdio://","--strict-config"],workspace,env)
            session=Lifecycle(transport,windows_fixture=windows_fixture)
            stage="initialize_and_config"
            session.handshake(home,workspace,8080,8192)
            report["checks"].append({"name":stage,"status":"passed"})
            for stage,fn in (("stdin_and_eof",lambda:session.stdin_roundtrip(workspace)),
                             ("explicit_terminate",lambda:session.stop_fixture(workspace,"terminate")),
                             ("native_timeout",lambda:session.stop_fixture(workspace,"timeout")),
                             ("post_stop_reuse",lambda:session.stdin_roundtrip(workspace)),
                             ("pty_resize",lambda:session.pty_resize(workspace)),
                             ("pty_ctrl_c",lambda:session.pty_interrupt(workspace)),
                             ("post_pty_reuse",lambda:session.stdin_roundtrip(workspace)),
                             ("tree_terminate",lambda:session.stop_tree(workspace,"tree_terminate")),
                             ("tree_timeout",lambda:session.stop_tree(workspace,"tree_timeout")),
                             ("post_tree_reuse",lambda:session.stdin_roundtrip(workspace)),
                             ("incremental_pty_channel",lambda:session.incremental_pty(workspace)),
                             ("explicit_pty_channel_close",lambda:session.channel_close(workspace)),
                             ("post_channel_reuse",lambda:session.stdin_roundtrip(workspace)),
                             ("leased_pty_tree_expiry",lambda:session.leased_pty_tree(workspace)),
                             ("post_lease_reuse",lambda:session.stdin_roundtrip(workspace)),
                             ("supervised_pty_expiry",lambda:session.supervised_pty_tree(workspace)),
                             ("post_supervisor_reuse",lambda:session.stdin_roundtrip(workspace)),
                             ("pty_disconnect_tree",lambda:session.disconnect_tree(workspace))):
                report["checks"].append({"name":stage,"status":"passed",**fn()})
            report["status"]="passed_lifecycle_fixture"
        except Exception as exc:
            detail=str(exc) if isinstance(exc,ValueError) else type(exc).__name__
            report["checks"].append({"name":stage,"status":"failed","reason":detail[:240]})
    except Exception as exc:
        report["checks"].append({"name":stage,"status":"failed","reason":type(exc).__name__})
        report["status"]="failed"
    finally:
        if transport is not None:
            try:report["process_cleanup_confirmed"]=transport.close() is True
            except Exception:pass
        report["directory_removed"]=remove_fixture(root)
        report["cleanup_confirmed"]=report["process_cleanup_confirmed"] and report["directory_removed"]
        if not report["cleanup_confirmed"]:
            report["status"]="failed"
            report["checks"].append({"name":"fixture_cleanup","status":"failed",
                "process_closed":report["process_cleanup_confirmed"],"directory_removed":report["directory_removed"]})
            if not report["directory_removed"]:report["retained_fixture"]=str(root)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",required=True,type=Path)
    parser.add_argument("--approve-ci-fixture",action="store_true")
    parser.add_argument("--windows-trusted-fixed-fixture",action="store_true")
    args=parser.parse_args()
    if not args.approve_ci_fixture:parser.error("Use only fixed fixtures in disposable CI.")
    report=run(args.codex,args.windows_trusted_fixed_fixture)
    print(json.dumps(report,indent=2))
    return 0 if report["status"]=="passed_lifecycle_fixture" else 1
if __name__=="__main__":raise SystemExit(main())
