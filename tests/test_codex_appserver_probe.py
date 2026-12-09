import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import codex_appserver_probe as p

class Fake:
    def __init__(self,argv,workspace,env,fail=None):
        self.messages=[];self.sent=[];self.fail=fail
        self.workspace=workspace;self.home=Path(env["CODEX_HOME"])
        assert argv[1:]==["app-server","--listen","stdio://","--strict-config"]
        assert env[p.KEY_ENV]=="fixture-key"
    def send(self,msg):
        self.sent.append(msg)
        if msg["method"]=="initialized":return
        method=msg["method"]
        if method=="initialize":r={"userAgent":"fixture","codexHome":str(self.home),"platformOs":"windows"}
        elif method=="config/read":
            r={"config":{"model":p.MODEL,"model_provider":p.PROVIDER,"model_context_window":8192,
                         "approval_policy":"never","sandbox_mode":"read-only","web_search":"disabled",
                         "analytics":{"enabled":False},"model_providers":{p.PROVIDER:{"base_url":p.provider_url(8080),
                         "wire_api":"responses","env_key":p.KEY_ENV}}}}
            if self.fail=="provider":r["config"]["model_providers"][p.PROVIDER]["base_url"]="https://example.invalid"
        elif method=="thread/start":
            r={"model":p.MODEL,"modelProvider":p.PROVIDER,"cwd":str(self.workspace),"approvalPolicy":"never",
               "sandbox":{"type":"readOnly","networkAccess":False},"thread":{"id":"fixture-thread"}}
            if self.fail=="sandbox":r["sandbox"]["networkAccess"]=True
        elif method=="turn/start":
            r={"turn":{"id":"fixture-turn"}}
            if self.fail=="approval":
                self.messages.append({"id":99,"method":"item/commandExecution/requestApproval","params":{}})
            else:
                self.messages.append({"method":"item/completed","params":{"threadId":"fixture-thread","turnId":"fixture-turn",
                   "item":{"type":"commandExecution" if self.fail=="tool" else "agentMessage","text":"UGIA_OK"}}})
                self.messages.append({"method":"turn/completed","params":{"threadId":"fixture-thread","turn":{"id":"fixture-turn","status":"completed"}}})
        else:raise AssertionError(method)
        self.messages.append({"id":msg["id"],"result":r})
    def receive(self,deadline):
        if not self.messages:raise TimeoutError()
        return self.messages.pop(0)
    def close(self):return self.fail!="cleanup"

class Tests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.exe=self.root/("codex.exe" if p.os.name=="nt" else "codex")
        self.exe.write_bytes(b"synthetic only")
        self.hash=hashlib.sha256(self.exe.read_bytes()).hexdigest()
    def run_probe(self,turn=False,fail=None):
        made=[]
        def factory(*args):
            t=Fake(*args,fail=fail);made.append(t);return t
        r=p.assess(self.exe,self.hash,self.root,8080,8192,"fixture-key",True,turn,factory)
        self.assertNotIn("fixture-key",str(r))
        self.assertFalse(r["production_enabled"])
        return r,[x["method"] for x in made[0].sent]
    def test_handshake_only(self):
        r,calls=self.run_probe()
        self.assertEqual(r["status"],"passed_handshake")
        self.assertEqual(calls,["initialize","initialized","config/read","thread/start"])
    def test_fixed_turn(self):
        r,calls=self.run_probe(True)
        self.assertEqual(r["status"],"passed_fixed_turn")
        self.assertIn("turn/start",calls)
    def test_provider_mismatch(self):
        r,calls=self.run_probe(True,"provider")
        self.assertEqual(r["status"],"failed");self.assertNotIn("thread/start",calls)
    def test_sandbox_mismatch(self):
        r,calls=self.run_probe(True,"sandbox")
        self.assertEqual(r["status"],"failed");self.assertNotIn("turn/start",calls)
    def test_server_approval_not_answered(self):
        r,calls=self.run_probe(True,"approval")
        self.assertEqual(r["status"],"failed")
        self.assertEqual(calls[-1],"turn/start")
    def test_tool_item_rejected(self):
        self.assertEqual(self.run_probe(True,"tool")[0]["status"],"failed")
    def test_cleanup_required(self):
        self.assertEqual(self.run_probe(False,"cleanup")[0]["status"],"failed")
    def test_config_has_no_key_or_cloud_provider(self):
        text=p.config_text(8080,8192)
        self.assertIn("http://127.0.0.1:8080/v1",text)
        self.assertNotIn("fixture-key",text)
        self.assertIn("[features]\nplugins = false\nremote_plugin = false\nrecommended_plugins = false\n",text)
        for port in (0,65536,"http://example.invalid"):
            with self.assertRaises(ValueError):p.config_text(port,8192)
    def test_consent(self):
        with self.assertRaises(ValueError):p.assess(self.exe,self.hash,self.root,8080,8192,"key")
if __name__=="__main__":unittest.main()
