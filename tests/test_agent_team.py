import json
from pathlib import Path
import tempfile
import threading
import unittest
from agent_team import Team, Teams, Specialist, SlotPool, capacity, GIB

class TeamTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        (self.root/"main.py").write_text("def example():\n    return 1\n",encoding="utf-8")
    def tearDown(self):self.tmp.cleanup()
    def test_capacity(self):
        self.assertEqual(capacity(2,"auto",8*GIB),2)
        for args in [(2,"auto",4*GIB),(2,"auto",None),(2,"sequential",12*GIB),(1,"auto",12*GIB),(2,"auto",12*GIB,True)]:
            self.assertEqual(capacity(*args),1)
    def test_read_only(self):
        r=Specialist(self.root,"test")
        r.step(lambda _:json.dumps({"action":"plan","steps":["read"]}))
        r.step(lambda _:json.dumps({"action":"edit","path":"new.py","content":"x=1"}))
        self.assertEqual(r.events[-1]["action"],"error")
        self.assertFalse((self.root/"new.py").exists())
        r.step(lambda _:json.dumps({"action":"mcp_list","server":"qa"}))
        self.assertEqual(r.events[-1]["action"],"error")
        r.step(lambda _:json.dumps({"action":"repo_map"}))
        self.assertIn("example",r.observations[-1]["result"])
    def test_parallel_round_and_synthesis(self):
        t=Team(self.root,"review","",2)
        def plan(messages,slot):
            return json.dumps({"tasks":[{"role":"A","objective":"Inspect API"},{"role":"B","objective":"Inspect tests"}]})
        self.assertEqual(t.round(plan,2,8*GIB)["state"],"running")
        barrier=threading.Barrier(2)
        def worker(messages,slot):
            barrier.wait(timeout=3)
            return json.dumps({"action":"plan","steps":["inspect"]})
        r=t.round(worker,2,8*GIB)
        self.assertEqual(r["metrics"]["peak_concurrent"],2)
        self.assertEqual([w["steps"] for w in r["workers"]],[1,1])
        def finish(messages,slot):
            return json.dumps({"action":"finish","summary":"No changes; read-only."})
        self.assertEqual(t.round(finish,2,8*GIB)["state"],"synthesis")
        self.assertEqual(t.round(lambda m,s:'{"summary":"Review complete, tests not run."}',2,8*GIB)["state"],"finished")
    def test_serial_and_degrade(self):
        t=Team(self.root,"review","",2)
        t.round(lambda m,s:'{"tasks":[{"role":"A","objective":"a"},{"role":"B","objective":"b"}]}',2,8*GIB)
        def error(m,s):raise RuntimeError("local inference failed")
        result=t.round(error,2,8*GIB)
        self.assertTrue(t.degraded)
        self.assertEqual(result["metrics"]["failures"],2)
    def test_registry_validation(self):
        t=Teams()
        with self.assertRaises(ValueError):t.start(self.root,".","goal",6)
        with self.assertRaises(ValueError):t.start(self.root,"../","goal")
        r=t.start(self.root,".","goal",2)
        self.assertEqual(t.get(r["id"]).cancel()["state"],"cancelled")
    def test_slot_release_after_error(self):
        p=SlotPool(1,lambda m,s: (_ for _ in ()).throw(RuntimeError("fail")))
        with self.assertRaises(RuntimeError):p([])
        self.assertEqual(p.slots.qsize(),1)
        self.assertEqual(p.active,0)
    def test_agents_md(self):
        import claude_compat as c
        (self.root/"AGENTS.md").write_text("Use local tests",encoding="utf-8")
        self.assertIn("AGENTS.md",c.inventory(self.root)["memory"])
        self.assertIn("Use local tests",c.context(self.root))
if __name__=="__main__":unittest.main()
