import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import execution_engine as e
import context_engine as c
from checkpoint_engine import Checkpoints
from agent_runtime import AgentRun
from agent_team import Specialist

class NextTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        (self.root/"tests").mkdir()
        (self.root/"tests"/"test_a.py").write_text("import unittest\n",encoding="utf-8")
    def tearDown(self):self.tmp.cleanup()
    def test_reported_tests(self):
        self.assertEqual(e.reported_test_count("Ran 0 tests in 0.000s\nOK"),0)
        self.assertEqual(e.reported_test_count("Ran 3 tests in 0.005s\nOK"),3)
        self.assertEqual(e.reported_test_count("no results"),0)
    def test_sandbox_args(self):
        argv=e.command(["docker","--host","local"],"python@sha256:"+"a"*64,"test",self.root,"python-unittest")
        for flag in ("--network","none","--read-only","--cap-drop","ALL","--pull","never","--pids-limit","--memory","--user"):
            self.assertIn(flag,argv)
        self.assertIn("readonly",next(x for x in argv if x.startswith("type=bind")))
        self.assertNotIn("--privileged",argv)
        with self.assertRaises(ValueError):e.command(["docker"],"python:latest","test",self.root,"python-unittest")
    def test_approval_and_snapshot_changed(self):
        image="python@sha256:"+"a"*64
        with patch.dict(os.environ,{"UGIA_TEST_IMAGE":image}),patch.object(e,"docker_base",return_value=["docker"]):
            review=e.prepare(self.root,"python-unittest")
            (self.root/"tests"/"test_a.py").write_text("changed")
            with self.assertRaises(ValueError):e.execute(self.root,review)
    def test_no_image(self):
        with patch.dict(os.environ,{"UGIA_TEST_IMAGE":""}):
            with self.assertRaises(ValueError):e.prepare(self.root,"python-unittest")
    def test_no_host_fallback(self):
        with patch.dict(os.environ,{"UGIA_TEST_IMAGE":"python@sha256:"+"a"*64}),patch.object(e,"docker_base",return_value=["docker"]),patch.object(e,"run_bounded",return_value={"exit_code":1,"output":"unavailable"}) as run:
            review=e.prepare(self.root,"python-unittest")
            with self.assertRaises(ValueError):e.execute(self.root,review)
            self.assertEqual(run.call_count,1)
    def test_test_approval(self):
        a=AgentRun(self.root,"review")
        a.step(lambda _: '{"action":"plan","steps":["test"]}')
        with patch.object(e,"prepare",return_value={"token":"opaque","profile":"python-unittest"}),patch.object(e,"execute",return_value={"passed":True}) as execute:
            r=a.step(lambda _: '{"action":"test","profile":"python-unittest"}')
            self.assertEqual(r["state"],"approval")
            execute.assert_not_called()
            a.decide(r["approval"]["decision"],True)
            execute.assert_called_once()
    def test_specialist_cannot_test(self):
        a=Specialist(self.root,"review")
        a.step(lambda _: '{"action":"plan","steps":["test"]}')
        a.step(lambda _: '{"action":"test","profile":"python-unittest"}')
        self.assertEqual(a.events[-1]["action"],"error")
    def test_scoped(self):
        (self.root/"src").mkdir()
        (self.root/"src"/"AGENTS.md").write_text("Nested rule")
        (self.root/".claude"/"rules").mkdir(parents=True)
        (self.root/".claude"/"rules"/"python.md").write_text("---\npaths:\n  - 'src/**/*.py'\n---\nPython rule")
        r=c.scoped(self.root,"src/main.py")
        self.assertIn("Nested rule",r["instructions"])
        self.assertIn("Python rule",r["instructions"])
        self.assertNotIn("Python rule",c.scoped(self.root,"tests/test_a.py")["instructions"])
        self.assertTrue(c.glob_matches("src/**/*.py","src/deep/x.py"))
        self.assertFalse(c.glob_matches("src/*.py","src/deep/x.py"))
    def test_checkpoint_roundtrip(self):
        db=self.root/"checkpoints.db"
        store=Checkpoints(db)
        id=store.save(".","goal",["plan"],[{"action":"read","detail":"main.py","raw":"secret"}],"summary")["id"]
        recovered=Checkpoints(db).get(id)
        self.assertEqual(recovered["objective"],"goal")
        self.assertNotIn("secret",json.dumps(recovered))
        self.assertEqual(len(store.list()),1)
        store.delete(id)
        self.assertEqual(store.list(),[])
if __name__=="__main__":unittest.main()
