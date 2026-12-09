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

WINDOWS_SHA="ce1945eb440b5481ed1233ebaf32b7056ee7e4e452fa62ffe1cbfb26103cdee0"
READY=b"READY\n"
INPUT=b"UGIA_STDIN\n"
ECHO=b"ECHO:"+INPUT
INPUT_SCRIPT="import sys;sys.stdout.buffer.write(b'READY\\n');sys.stdout.buffer.flush();data=sys.stdin.buffer.read(256);sys.stdout.buffer.write(b'ECHO:'+data);sys.stdout.buffer.flush()"
WAIT_SCRIPT="import os,sys,time;sys.stdout.buffer.write(('PID:'+str(os.getpid())+'\\n').encode());sys.stdout.buffer.flush();time.sleep(30);sys.stdout.buffer.write(b'UNEXPECTED_COMPLETION\\n');sys.stdout.buffer.flush()"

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
        if kind not in {"stdin","terminate","timeout"}:raise ValueError("Unknown fixed fixture.")
        self.process="ugia-lifecycle-"+kind
        self.output={"stdout":bytearray(),"stderr":bytearray()};self.deltas=0
        body={"command":[str(Path(sys.executable).resolve()),"-I","-S","-B","-c",
              INPUT_SCRIPT if kind=="stdin" else WAIT_SCRIPT],
              "cwd":str(workspace),"sandboxPolicy":dict(self.policy),
              "env":{KEY_ENV:None},"timeoutMs":timeout,"outputBytesCap":16384,
              "processId":self.process,"streamStdoutStderr":True,"streamStdin":kind=="stdin"}
        return self.submit("command/exec",body)
    def wait_ready(self,ident,predicate):
        while not predicate(bytes(self.output["stdout"])):
            if ident in self.results:raise ValueError("Fixture exited before readiness.")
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
                             ("post_stop_reuse",lambda:session.stdin_roundtrip(workspace))):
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
