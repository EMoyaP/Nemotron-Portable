"""CI-only native App Server file/process RPC checks in the existing isolated Linux container.
Fixed canaries only. The container, not Codex's host sandbox, provides isolation here.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

from codex_appserver_probe import Session, Stdio, config_text, KEY_ENV
from codex_sandbox_probe import clean_env, verify_binary
from codex_native_ci import digest, RELEASE, RELEASE_SOURCE, ARCHIVE_SHA256, KEY

CANARY=b"UGIA_NATIVE_FILE\n"
OUT=b"UGIA_NATIVE_STDOUT\n"
ERR=b"UGIA_NATIVE_STDERR\n"
# A fixed argv fixture, not model-generated or operator-provided commands.
SCRIPT="import sys;print('UGIA_NATIVE_STDOUT',flush=True);print('UGIA_NATIVE_STDERR',file=sys.stderr,flush=True);sys.exit(int(sys.argv[1]))"
EXTERNAL_POLICY={"type":"externalSandbox","networkAccess":"restricted"}

def decode(value):
    if not isinstance(value,str) or len(value)>65536:raise ValueError("Invalid fixture base64.")
    return base64.b64decode(value,validate=True)

class ToolsSession(Session):
    def __init__(self,transport,seconds=120):
        super().__init__(transport,seconds)
        self.process=None
        self.output={"stdout":bytearray(),"stderr":bytearray()}
        self.deltas=0
    def notification(self,msg):
        if msg.get("method")!="command/exec/outputDelta":
            return super().notification(msg)
        if "id" in msg or self.process is None:raise ValueError("Unexpected process event.")
        p=msg.get("params",{})
        if p.get("processId")!=self.process or p.get("stream") not in self.output or p.get("capReached") is not False:
            raise ValueError("Unexpected process identity, stream or truncation.")
        chunk=decode(p.get("deltaBase64"))
        output=self.output[p["stream"]]
        self.deltas+=1
        if self.deltas>128 or len(output)+len(chunk)>16384:raise ValueError("Fixture output cap.")
        output.extend(chunk)
    def files(self,workspace):
        folder=workspace/"native"
        path=folder/"sample.txt"
        self.request("fs/createDirectory",{"path":str(folder),"recursive":False})
        if not folder.is_dir():raise ValueError("Directory not created.")
        self.request("fs/writeFile",{"path":str(path),"dataBase64":base64.b64encode(CANARY).decode("ascii")})
        if not path.is_file() or path.read_bytes()!=CANARY:raise ValueError("Native write did not create exact bytes.")
        r=self.request("fs/readFile",{"path":str(path)})
        if decode(r.get("dataBase64"))!=CANARY:raise ValueError("Native read content mismatch.")
        meta=self.request("fs/getMetadata",{"path":str(path)})
        if meta.get("isFile") is not True or meta.get("isDirectory") is not False or meta.get("isSymlink") is not False:
            raise ValueError("Unexpected native file metadata.")
        listing=self.request("fs/readDirectory",{"path":str(folder)}).get("entries")
        if not isinstance(listing,list) or len(listing)!=1:
            raise ValueError("Unexpected native listing.")
        entry=listing[0]
        if entry.get("fileName")!="sample.txt" or entry.get("isFile") is not True or entry.get("isDirectory") is not False:
            raise ValueError("Unexpected native listing entry.")
        return {"sha256":hashlib.sha256(CANARY).hexdigest(),"operations":5}
    def command(self,workspace,exit_code,stream):
        if type(exit_code) is not int or exit_code not in (0,7) or type(stream) is not bool:
            raise ValueError("Only fixed command fixture.")
        # Native Codex command service, with the *already enforced* external
        # container policy. This is NOT a native OS sandbox acceptance test.
        body={"command":[str(Path(sys.executable).resolve()),"-I","-S","-B","-c",SCRIPT,str(exit_code)],
              "cwd":str(workspace),"sandboxPolicy":dict(EXTERNAL_POLICY),
              "env":{KEY_ENV:None},"timeoutMs":10000,"outputBytesCap":16384}
        if stream:
            self.process="ugia-fixed-process"
            self.output={"stdout":bytearray(),"stderr":bytearray()};self.deltas=0
            body.update({"processId":self.process,"streamStdoutStderr":True})
        try:
            r=self.request("command/exec",body)
            if r.get("exitCode")!=exit_code:raise ValueError("Native process exit code mismatch.")
            if stream:
                if r.get("stdout")!="" or r.get("stderr")!="" or self.deltas<2:
                    raise ValueError("Missing or duplicated streamed output.")
                if bytes(self.output["stdout"])!=OUT or bytes(self.output["stderr"])!=ERR:
                    raise ValueError("Native stream mismatch.")
                return {"exit_code":exit_code,"delta_events":self.deltas}
            if r.get("stdout")!=OUT.decode() or r.get("stderr")!=ERR.decode():
                raise ValueError("Native buffered output mismatch.")
            return {"exit_code":exit_code}
        finally:self.process=None

def run(binary,transport_factory=Stdio):
    if sys.platform!="linux":raise ValueError("CI-only Linux container fixture.")
    exe=Path(binary).resolve()
    sha=digest(exe)
    verify_binary(exe,sha)
    report={"schema":1,"release":RELEASE,"release_source":RELEASE_SOURCE,
            "archive_sha256":ARCHIVE_SHA256,"binary_sha256":sha,
            "scope":"linux_external_container_fixed_fixture","checks":[],
            "status":"failed","cleanup_confirmed":False,"native_host_sandbox_validated":False,
            "production_enabled":False,"real_model_inference":False}
    with tempfile.TemporaryDirectory(prefix="ugia-native-tools-") as directory:
        root=Path(directory).resolve()
        home=root/"codex-home";home.mkdir()
        workspace=root/"workspace";workspace.mkdir()
        (home/"config.toml").write_text(config_text(8080,8192),encoding="utf-8")
        env=clean_env(home);env[KEY_ENV]=KEY
        t=None;stage="startup";start=time.monotonic()
        try:
            t=transport_factory([str(exe),"app-server","--listen","stdio://","--strict-config"],workspace,env)
            session=ToolsSession(t)
            stage="initialize_and_config"
            session.handshake(home,workspace,8080,8192)
            report["checks"].append({"name":stage,"status":"passed"})
            stage="native_filesystem"
            report["checks"].append({"name":stage,"status":"passed",**session.files(workspace)})
            for stage,code,stream in (("native_buffered_success",0,False),
                                     ("native_buffered_failure",7,False),
                                     ("native_streamed_success",0,True)):
                result=session.command(workspace,code,stream)
                report["checks"].append({"name":stage,"status":"passed",**result})
            report["status"]="passed_native_tools"
        except Exception as exc:
            detail=str(exc) if isinstance(exc,ValueError) else type(exc).__name__
            report["checks"].append({"name":stage,"status":"failed","reason":detail[:240]})
        finally:
            if t is not None:
                try:report["cleanup_confirmed"]=t.close() is True
                except Exception:pass
            if not report["cleanup_confirmed"]:report["status"]="failed"
            report["seconds"]=round(time.monotonic()-start,3)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",required=True,type=Path)
    parser.add_argument("--approve-ci-fixture",action="store_true")
    args=parser.parse_args()
    if not args.approve_ci_fixture:parser.error("Use only fixed fixtures in the isolated CI container.")
    report=run(args.codex)
    print(json.dumps(report,indent=2))
    return 0 if report["status"]=="passed_native_tools" else 1

if __name__=="__main__":raise SystemExit(main())
