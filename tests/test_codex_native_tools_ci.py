import base64
from pathlib import Path
import tempfile
import unittest

import codex_native_tools_ci as t

class FakeTransport:
    def __init__(self,bad=None):
        self.sent=[];self.queue=[];self.bad=bad
    def send(self,msg):
        self.sent.append(msg)
        p=msg["params"];m=msg["method"]
        if m=="fs/createDirectory":
            Path(p["path"]).mkdir();r={}
        elif m=="fs/writeFile":
            Path(p["path"]).write_bytes(t.decode(p["dataBase64"]));r={}
        elif m=="fs/readFile":
            r={"dataBase64":base64.b64encode(Path(p["path"]).read_bytes()).decode()}
            if self.bad=="file":r["dataBase64"]="bm8="
        elif m=="fs/getMetadata":r={"isFile":True,"isDirectory":False,"isSymlink":False}
        elif m=="fs/readDirectory":r={"entries":[{"fileName":"sample.txt","isFile":True,"isDirectory":False}]}
        elif m=="command/exec":
            code=int(p["command"][-1])
            r={"exitCode":code,"stdout":t.OUT.decode(),"stderr":t.ERR.decode()}
            if self.bad=="exit":r["exitCode"]=99
            if p.get("streamStdoutStderr"):
                r["stdout"]=r["stderr"]=""
                for stream,data in (("stdout",t.OUT),("stderr",t.ERR)):
                    self.queue.append({"method":"command/exec/outputDelta","params":{
                        "processId":"wrong" if self.bad=="id" else p["processId"],"stream":stream,
                        "deltaBase64":base64.b64encode(data).decode(),"capReached":self.bad=="cap"}})
        else:raise AssertionError(m)
        self.queue.append({"id":msg["id"],"result":r})
    def receive(self,deadline):return self.queue.pop(0)

class ToolsTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
    def test_native_file_contract(self):
        fake=FakeTransport();s=t.ToolsSession(fake)
        self.assertEqual(s.files(self.root)["operations"],5)
        self.assertEqual((self.root/"native"/"sample.txt").read_bytes(),t.CANARY)
    def test_read_mismatch(self):
        with self.assertRaises(ValueError):t.ToolsSession(FakeTransport("file")).files(self.root)
    def test_buffered_exit_status(self):
        fake=FakeTransport();s=t.ToolsSession(fake)
        self.assertEqual(s.command(self.root,0,False)["exit_code"],0)
        self.assertEqual(s.command(self.root,7,False)["exit_code"],7)
        p=fake.sent[0]["params"]
        self.assertEqual(p["sandboxPolicy"],t.EXTERNAL_POLICY)
        self.assertIsNone(p["env"][t.KEY_ENV])
        self.assertEqual(p["timeoutMs"],10000)
    def test_stream(self):
        self.assertEqual(t.ToolsSession(FakeTransport()).command(self.root,0,True)["delta_events"],2)
    def test_stream_id_and_cap_fail_closed(self):
        for bad in ("id","cap"):
            with self.assertRaises(ValueError):t.ToolsSession(FakeTransport(bad)).command(self.root,0,True)
    def test_invalid_exit_code(self):
        with self.assertRaises(ValueError):t.ToolsSession(FakeTransport("exit")).command(self.root,0,False)
        with self.assertRaises(ValueError):t.ToolsSession(FakeTransport()).command(self.root,99,False)
    def test_invalid_base64(self):
        with self.assertRaises(ValueError):t.decode("not base64!")
if __name__=="__main__":unittest.main()
