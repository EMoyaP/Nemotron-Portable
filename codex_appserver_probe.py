"""Opt-in native Codex App Server acceptance; disposable offline host only."""
import argparse
import getpass
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time
import uuid

from codex_sandbox_probe import UPSTREAM, verify_binary, clean_env
from worktree_engine import directory
from model_policy import validate_id

MODEL="qwen4-local"
PROVIDER="ugia_local"
KEY_ENV="UGIA_PROBE_API_KEY"
MAX_LINE=512*1024
MAX_TOTAL=4*1024*1024
MAX_EVENTS=2048
SAFE_ITEMS={"userMessage","agentMessage","reasoning","plan"}

def provider_url(port):
    if type(port) is not int or not 1<=port<=65535:raise ValueError("Invalid local port.")
    return "http://127.0.0.1:"+str(port)+"/v1"

def config_text(port,context,model=MODEL):
    model=validate_id(model)
    if type(context) is not int or not 8192<=context<=32768:raise ValueError("Use measured slot context, 8192–32768.")
    return f'''model = "{model}"
model_provider = "{PROVIDER}"
model_context_window = {context}
approval_policy = "never"
sandbox_mode = "read-only"
web_search = "disabled"
check_for_update_on_startup = false
allow_login_shell = false
[analytics]
enabled = false
[feedback]
enabled = false
[apps._default]
enabled = false
[features]
plugins = false
remote_plugin = false
recommended_plugins = false
[model_providers.{PROVIDER}]
name = "UGIA local fixture"
base_url = "{provider_url(port)}"
env_key = "{KEY_ENV}"
wire_api = "responses"
requires_openai_auth = false
supports_websockets = false
request_max_retries = 0
stream_max_retries = 0
stream_idle_timeout_ms = 90000
'''

class Stdio:
    """Small client transport for the upstream JSON-lines protocol, not an agent engine."""
    def __init__(self,argv,cwd,env):
        self.incoming=queue.Queue(maxsize=32)
        self.stop=threading.Event()
        self.failure=None
        self.proc=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,shell=False)
        self.reader=threading.Thread(target=self._read,daemon=True)
        self.reader.start()
    def _read(self):
        total=0
        try:
            while not self.stop.is_set():
                raw=self.proc.stdout.readline(MAX_LINE+1)
                if not raw:break
                total+=len(raw)
                if len(raw)>MAX_LINE or total>MAX_TOTAL:raise ValueError("App Server output limit.")
                msg=json.loads(raw)
                if not isinstance(msg,dict):raise ValueError("Invalid RPC message.")
                self.incoming.put_nowait(msg)
        except Exception:
            self.failure="App Server output invalid, excessive or queue full."
        finally:self.stop.set()
    def send(self,obj):
        raw=json.dumps(obj,ensure_ascii=True,separators=(",",":")).encode("utf-8")+b"\n"
        if len(raw)>16384 or self.proc.poll() is not None:raise ValueError("App Server unavailable.")
        self.proc.stdin.write(raw);self.proc.stdin.flush()
    def receive(self,deadline):
        while time.monotonic()<deadline:
            if self.failure:raise ValueError(self.failure)
            try:return self.incoming.get(timeout=min(.2,max(.001,deadline-time.monotonic())))
            except queue.Empty:
                if self.stop.is_set():raise ValueError("App Server closed the protocol stream.")
        raise TimeoutError("App Server response deadline.")
    def disconnect_input(self):
        """Close the client write side without sending a termination RPC."""
        self.proc.stdin.close()
    def close(self):
        # This is immediate-process cleanup only, not a process-tree sandbox.
        try:self.disconnect_input()
        except OSError:pass
        try:self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
        self.stop.set()
        self.reader.join(timeout=2)
        if not self.reader.is_alive():self.proc.stdout.close()
        return self.proc.poll() is not None and not self.reader.is_alive()

class Session:
    def __init__(self,transport,seconds=180,model=MODEL):
        self.model=validate_id(model)
        self.transport=transport
        self.deadline=time.monotonic()+seconds
        self.serial=0
        self.events=[]
        self.thread=None
        self.turn=None
        self.completed=None
        self.messages=[]
        self.turn_allowed=False
    def notification(self,msg):
        if "id" in msg:
            # No server-initiated approval, dynamic tool, or OAuth requests accepted.
            raise ValueError("Unexpected server request; probe stopped without approval.")
        method=msg.get("method")
        if not isinstance(method,str):raise ValueError("Invalid notification.")
        self.events.append(method)
        if len(self.events)>MAX_EVENTS:raise ValueError("Notification limit.")
        params=msg.get("params",{})
        if method=="error":raise ValueError("App Server reported an error.")
        if method in {"item/started","item/completed"}:
            if not self.turn_allowed or params.get("threadId")!=self.thread:
                raise ValueError("Unexpected thread item.")
            item=params.get("item",{})
            if item.get("type") not in SAFE_ITEMS:raise ValueError("Non-text/tool item observed; stop.")
            if method=="item/completed" and item["type"]=="agentMessage":
                self.messages.append((params.get("turnId"),item.get("text")))
        if method=="turn/completed":
            if not self.turn_allowed or params.get("threadId")!=self.thread or self.completed is not None:
                raise ValueError("Unexpected turn completion.")
            self.completed=params.get("turn")
    def request(self,method,params):
        self.serial+=1
        ident=self.serial
        self.transport.send({"id":ident,"method":method,"params":params})
        while True:
            msg=self.transport.receive(self.deadline)
            if "method" in msg:self.notification(msg);continue
            if type(msg.get("id")) is not int or msg["id"]!=ident or "error" in msg:
                raise ValueError("RPC rejected or unexpected response: "+method)
            if not isinstance(msg.get("result"),dict):raise ValueError("Missing RPC result.")
            return msg["result"]
    def handshake(self,home,workspace,port,context):
        r=self.request("initialize",{"clientInfo":{"name":"ugia-probe","title":"UGIA fixture","version":"0.22.6"},
                                      "capabilities":{"experimentalApi":True,"explicitGatewayOauth":True}})
        if not isinstance(r.get("userAgent"),str) or not r["userAgent"] or Path(r.get("codexHome","")).resolve()!=home:
            raise ValueError("App Server identity or private CODEX_HOME mismatch.")
        self.transport.send({"method":"initialized"})
        c=self.request("config/read",{"cwd":str(workspace),"includeLayers":False}).get("config",{})
        expected={"model":self.model,"model_provider":PROVIDER,"model_context_window":context,
                  "approval_policy":"never","sandbox_mode":"read-only","web_search":"disabled"}
        if not isinstance(c,dict) or any(c.get(k)!=v for k,v in expected.items()):
            raise ValueError("Effective configuration mismatch; no thread started.")
        p=c.get("model_providers",{}).get(PROVIDER,{})
        if any(p.get(k)!=v for k,v in {"base_url":provider_url(port),"wire_api":"responses","env_key":KEY_ENV}.items()):
            raise ValueError("Local provider not verified in effective configuration.")
        if p.get("requires_openai_auth",False) or p.get("supports_websockets",False):
            raise ValueError("Unexpected provider authentication or transport.")
        if c.get("analytics",{}).get("enabled") is not False:
            raise ValueError("Analytics disabled state not confirmed.")
        return {"user_agent":r["userAgent"][:200],"platform_os":r.get("platformOs"),
                "provider":PROVIDER,"model":self.model}
    def start_thread(self,workspace):
        r=self.request("thread/start",{"model":self.model,"modelProvider":PROVIDER,"cwd":str(workspace),
            "approvalPolicy":"never","sandbox":"read-only","ephemeral":True,"environments":[],
            "baseInstructions":"Return the exact fixed fixture answer. Do not call tools or access files."})
        sandbox=r.get("sandbox",{})
        thread=r.get("thread",{})
        if (r.get("model")!=self.model or r.get("modelProvider")!=PROVIDER or
            Path(r.get("cwd","")).resolve()!=workspace or r.get("approvalPolicy")!="never" or
            sandbox.get("type")!="readOnly" or sandbox.get("networkAccess") is not False or
            not isinstance(thread.get("id"),str) or not thread["id"]):
            raise ValueError("Effective thread configuration mismatch.")
        self.thread=thread["id"]
    def fixed_turn(self):
        if not self.thread:raise ValueError("No verified fixture thread.")
        self.turn_allowed=True
        r=self.request("turn/start",{"threadId":self.thread,"input":[{"type":"text",
          "text":"Reply with exactly UGIA_OK. Do not use any tool.","textElements":[]}]})
        self.turn=r.get("turn",{}).get("id")
        if not isinstance(self.turn,str) or not self.turn:raise ValueError("Missing turn ID.")
        while self.completed is None:self.notification(self.transport.receive(self.deadline))
        if self.completed.get("id")!=self.turn or self.completed.get("status")!="completed":
            raise ValueError("Fixture turn did not complete successfully.")
        if len(self.messages)!=1 or self.messages[0][0]!=self.turn or not isinstance(self.messages[0][1],str) or self.messages[0][1].strip()!="UGIA_OK":
            raise ValueError("Unexpected fixed fixture answer.")
        return {"exact_text":True}

def assess(binary,digest,area,port,context,key,approved=False,run_turn=False,transport_factory=Stdio,model=MODEL):
    if approved is not True:raise ValueError("Confirm disposable offline host and fixed fixtures.")
    if not isinstance(key,str) or not key or len(key)>4096:raise ValueError("Dedicated local model API key required.")
    model=validate_id(model)
    config=config_text(port,context,model)
    exe=verify_binary(binary,digest)
    root=directory(area)
    if root==Path.home().resolve() or root==Path(root.anchor):raise ValueError("Use dedicated acceptance directory.")
    folder=root/("ugia-appserver-"+uuid.uuid4().hex)
    folder.mkdir(mode=0o700)
    workspace=folder/"workspace";workspace.mkdir()
    home=folder/"codex-home";home.mkdir()
    (home/"config.toml").write_text(config,encoding="utf-8")
    env=clean_env(home);env[KEY_ENV]=key
    report={"schema":1,"upstream_reference":UPSTREAM,"binary_sha256":digest,"model":model,
            "provider":PROVIDER,"fixture_directory":str(folder),"status":"blocked",
            "checks":[],"fixed_turn_requested":run_turn,"cleanup_confirmed":False,
            "production_enabled":False,"sandbox_certified":False}
    transport=None
    start=time.monotonic()
    stage="startup"
    try:
        verify_binary(exe,digest)
        transport=transport_factory([str(exe),"app-server","--listen","stdio://","--strict-config"],workspace,env)
        session=Session(transport,model=model)
        stage="initialize_and_config"
        info=session.handshake(home,workspace,port,context)
        report["checks"].append({"name":stage,"status":"passed",**info})
        stage="ephemeral_thread"
        session.start_thread(workspace)
        report["checks"].append({"name":stage,"status":"passed"})
        if run_turn:
            stage="fixed_text_turn"
            details=session.fixed_turn()
            report["checks"].append({"name":stage,"status":"passed",**details})
        report["status"]="passed_fixed_turn" if run_turn else "passed_handshake"
    except Exception as exc:
        # Never retain arbitrary upstream payloads, key, stderr, or generated output.
        report["checks"].append({"name":stage,"status":"failed","error_type":type(exc).__name__})
        report["status"]="failed"
    finally:
        if transport is not None:
            try:report["cleanup_confirmed"]=transport.close() is True
            except Exception:pass
        if not report["cleanup_confirmed"]:report["status"]="failed"
        report["seconds"]=round(time.monotonic()-start,3)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",required=True,type=Path)
    parser.add_argument("--sha256",required=True)
    parser.add_argument("--acceptance-directory",required=True,type=Path)
    parser.add_argument("--port",type=int,default=8080)
    parser.add_argument("--context",type=int,required=True)
    parser.add_argument("--model",default=MODEL,help="Exact configured local alias.")
    parser.add_argument("--approve-fixed-fixtures",action="store_true")
    parser.add_argument("--confirm-disposable-offline-host",action="store_true")
    parser.add_argument("--run-fixed-turn",action="store_true")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if not (args.approve_fixed_fixtures and args.confirm_disposable_offline_host):
        parser.error("Use a disposable host with externally enforced no external network; explicit consent required.")
    key=getpass.getpass("Dedicated local llama.cpp API key: ")
    report=assess(args.codex,args.sha256,args.acceptance_directory,args.port,args.context,key,True,args.run_fixed_turn,model=args.model)
    text=json.dumps(report,ensure_ascii=True,indent=2)
    if args.output:
        with args.output.open("x",encoding="utf-8") as out:out.write(text+"\n")
    print(text)
    return 0 if report["status"] in {"passed_handshake","passed_fixed_turn"} else 1
if __name__=="__main__":raise SystemExit(main())
