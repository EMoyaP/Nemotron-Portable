import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from agent_runtime import Agents, AgentRun, list_files

class AgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        (self.root/"main.py").write_text("x=1\n",encoding="utf-8")
        self.run=AgentRun(self.root,"test objective")
    def tearDown(self): self.tmp.cleanup()
    def step(self, action, **kwargs):
        return self.run.step(lambda messages:json.dumps(dict(action=action,**kwargs)))
    def plan(self): self.step("plan",steps=["Inspect","Fix","Check"])
    def test_plan_required(self):
        self.step("list")
        self.assertEqual(self.run.events[-1]["action"],"error")
    def test_read_search_syntax(self):
        self.plan()
        self.step("search",query="x=1")
        self.assertIn("main.py",self.run.observations[-1]["result"])
        self.step("read",path="main.py")
        self.step("syntax",path="main.py")
        self.assertIn('"syntax_ok": true',self.run.observations[-1]["result"])
    def test_edit_approval(self):
        self.plan()
        self.step("read",path="main.py")
        r=self.step("edit",path="main.py",content="x=2\n")
        self.assertEqual(r["state"],"approval")
        self.assertEqual((self.root/"main.py").read_text(),"x=1\n")
        self.assertNotIn("token",r["approval"])
        d=r["approval"]["decision"]
        self.run.decide(d,True)
        self.assertEqual((self.root/"main.py").read_text(),"x=2\n")
        with self.assertRaises(ValueError): self.run.decide(d,True)
    def test_reject_stops(self):
        self.plan()
        r=self.step("edit",path="new.py",content="x=2\n")
        self.assertEqual(self.run.decide(r["approval"]["decision"],False)["state"],"cancelled")
        self.assertFalse((self.root/"new.py").exists())
    def test_existing_read_required(self):
        self.plan()
        self.step("edit",path="main.py",content="x=2")
        self.assertEqual(self.run.events[-1]["action"],"error")
    def test_invalid_actions_and_traversal(self):
        self.plan()
        self.step("terminal",command="echo x")
        self.assertEqual(self.run.events[-1]["action"],"error")
        self.step("read",path="../outside.py")
        self.assertEqual(self.run.events[-1]["action"],"error")
    def test_sensitive(self):
        (self.root/"credentials.json").write_text("{}")
        (self.root/".env").write_text("secret")
        self.assertEqual(list(list_files(self.root)),["main.py"])
    def test_large_file_patch_preserves_content(self):
        original="first=1\n"+"# filler\n"*600+"last=2\n"
        (self.root/"large.py").write_text(original,encoding="utf-8")
        self.plan()
        self.step("read",path="large.py")
        self.step("edit",path="large.py",content="first=3\n")
        self.assertEqual(self.run.events[-1]["action"],"error")
        self.step("read_lines",path="large.py",start=1,end=2)
        r=self.step("patch",path="large.py",old="first=1",new="first=3")
        self.assertEqual(r["state"],"approval")
        self.run.decide(r["approval"]["decision"],True)
        self.assertEqual((self.root/"large.py").read_text(),original.replace("first=1","first=3"))
    def test_patch_ambiguous(self):
        (self.root/"repeat.py").write_text("x=1\nx=1\n",encoding="utf-8")
        self.plan()
        self.step("read",path="repeat.py")
        self.step("patch",path="repeat.py",old="x=1",new="x=2")
        self.assertEqual(self.run.events[-1]["action"],"error")
    def test_read_digest_change(self):
        self.plan()
        self.step("read",path="main.py")
        (self.root/"main.py").write_text("x=9\n",encoding="utf-8")
        self.step("edit",path="main.py",content="x=2\n")
        self.assertEqual(self.run.events[-1]["action"],"error")
    def test_limit(self):
        self.run.limit=2
        self.plan()
        self.assertEqual(self.step("list")["state"],"limit")
        with self.assertRaises(ValueError): self.step("finish",summary="done")
    def test_mcp_requires_review_and_discovery(self):
        self.plan()
        self.step("mcp_call",server="qa",tool="search",arguments={})
        self.assertEqual(self.run.events[-1]["action"],"error")
        with patch.object(self.run.mcp,"prepare",return_value={"token":"opaque","server":"qa"}),patch.object(self.run.mcp,"approve",return_value={"tools":[{"name":"search"}]}) as approved:
            r=self.step("mcp_list",server="qa")
            approved.assert_not_called()
            self.run.decide(r["approval"]["decision"],True)
            approved.assert_called_once_with("opaque")
            self.assertIn("search",self.run.mcp_catalog["qa"])
        with patch.object(self.run.mcp,"prepare",return_value={"token":"opaque2","server":"qa"}),patch.object(self.run.mcp,"approve",return_value={"result":{"evidence":"actual"}}):
            r=self.step("mcp_call",server="qa",tool="search",arguments={"q":"x"})
            self.run.decide(r["approval"]["decision"],True)
            self.assertIn("actual",self.run.observations[-1]["result"])
    def test_cancel_pending(self):
        self.plan()
        r=self.step("edit",path="new.py",content="x=2")
        self.run.cancel()
        with self.assertRaises(ValueError): self.run.decide(r["approval"]["decision"],True)
        self.assertFalse((self.root/"new.py").exists())
    def test_agent_registry(self):
        a=Agents()
        r=a.start(self.root,".","objective")
        self.assertEqual(a.get(r["id"]).project,self.root)
        with self.assertRaises(ValueError): a.start(self.root,"../","objective")
    def test_invalid_json_recovers(self):
        self.run.step(lambda messages:"not json")
        self.assertEqual(self.run.state,"ready")
        self.plan()
        self.assertTrue(self.run.plan)
    def test_strict_action_repair_and_fence(self):
        replies=iter(["not JSON",'\x60\x60\x60json\n{"action":"plan","steps":["create"]}\n\x60\x60\x60'])
        r=self.run.step(lambda messages:next(replies),repair=True)
        self.assertEqual(r["plan"],["create"])
        self.assertEqual(r["steps"],1)
        self.assertEqual(r["events"][0]["diagnostic"]["code"],"invalid_json")
    def test_duplicate_and_invalid_action(self):
        r=self.run.step(lambda messages:'{"action":"plan","action":"plan","steps":["x"]}',repair=True)
        self.assertEqual(r["state"],"failed")
        self.assertEqual(r["diagnostic"]["code"],"duplicate_key")
        self.assertIn("action",r["diagnostic"]["raw_preview"])
    def test_plan_repair_exhaustion_no_write(self):
        r=self.run.step(lambda messages:'{"action":"edit","path":"new.py","content":"x=1"}',repair=True)
        self.assertEqual(r["state"],"failed")
        self.assertEqual(r["diagnostic"]["code"],"plan_required")
        self.assertFalse((self.root/"new.py").exists())
    def test_physical_web_files_with_visible_approvals(self):
        project=self.root/"hola-mundo-moderna";project.mkdir()
        html='<link rel="stylesheet" href="styles.css"><button id="hello">Hola</button><script src="script.js"></script>'
        (project/"index.html").write_text(html,encoding="utf-8")
        run=AgentRun(project,"Create responsive website")
        def step(action,**fields):
            return run.step(lambda messages:json.dumps(dict(action=action,**fields)),repair=True)
        self.assertTrue(step("plan",steps=["Inspect","Create CSS and JS","Verify"])["plan"])
        for path,content in [("styles.css","body{display:grid;background:linear-gradient(45deg,blue,cyan)}"),("script.js",'document.querySelector("#hello").onclick=e=>e.target.textContent="Hola de nuevo";')]:
            r=step("edit",path=path,content=content)
            self.assertEqual(r["state"],"approval")
            self.assertFalse((project/path).exists())
            run.decide(r["approval"]["decision"],True)
            self.assertEqual((project/path).read_text(encoding="utf-8"),content)
        for path in ("index.html","styles.css","script.js"):step("read",path=path)
        self.assertIn('href="styles.css"',(project/"index.html").read_text())
        self.assertIn('src="script.js"',(project/"index.html").read_text())
        r=step("finish",summary="Files exist and relative links verified.")
        self.assertEqual(r["state"],"finished")
        self.assertEqual(sum(e["action"]=="approved_edit" for e in r["events"]),2)
    def test_running_cancel_discards_late_output(self):
        import threading
        entered=threading.Event();release=threading.Event()
        def infer(messages):
            entered.set()
            if not release.wait(5):raise RuntimeError("fixture timeout")
            return '{"action":"plan","steps":["late"]}'
        result=[]
        thread=threading.Thread(target=lambda:result.append(self.run.step(infer,repair=True)))
        thread.start()
        try:
            self.assertTrue(entered.wait(2))
            with self.run.lock:self.assertEqual(self.run.view()["state"],"running")
            self.assertEqual(self.run.cancel()["state"],"cancelling")
        finally:release.set();thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result[0]["state"],"cancelled")
        self.assertEqual(result[0]["plan"],[])
if __name__=="__main__": unittest.main()
