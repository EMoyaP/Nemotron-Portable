import json
from pathlib import Path
import tempfile
import unittest
from experience_engine import Experiences
from agent_runtime import Agents

class ExperienceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name).resolve()
        self.projects=self.root/"projects"
        self.a=self.projects/"alpha";self.a.mkdir(parents=True)
        self.b=self.projects/"beta";self.b.mkdir()
        self.memory=Experiences(self.root/"memory.sqlite3")
    def tearDown(self):self.temp.cleanup()
    def test_scope_and_explicit_shared(self):
        private=self.memory.save(self.a,"Python tests","Use unittest discovery.")["id"]
        shared=self.memory.save(self.a,"Python tests","Inspect the test count.",True)["id"]
        self.assertEqual(self.memory.list(self.b),[])
        self.assertEqual([x["id"] for x in self.memory.list(self.b,True)],[shared])
        self.assertEqual([x["id"] for x in self.memory.list(self.a)],[private])
    def test_no_database_without_save(self):
        self.assertEqual(self.memory.retrieve(self.a,"Python"),[])
        self.assertFalse(self.memory.path.exists())
    def test_relevance(self):
        self.memory.save(self.a,"Python REST","Check HTTP status.")
        self.memory.save(self.a,"Rust cargo","Inspect Cargo.lock.")
        self.assertEqual(self.memory.retrieve(self.a,"Python REST API")[0]["title"],"Python REST")
        self.assertEqual(self.memory.retrieve(self.a,"Flutter"),[])
    def test_feedback_ranking(self):
        good=self.memory.save(self.a,"Python tests","Use test discovery.")["id"]
        bad=self.memory.save(self.a,"Python tests","Use a test script.")["id"]
        self.memory.rate(self.a,good,"r1",True,{good,bad})
        self.memory.rate(self.a,bad,"r1",False,{good,bad})
        self.assertEqual(self.memory.retrieve(self.a,"Python tests")[0]["id"],good)
        self.memory.rate(self.a,good,"r1",True,{good})
        self.assertEqual(next(x for x in self.memory.list(self.a) if x["id"]==good)["votes"],1)
    def test_no_unretrieved_or_cross_scope_feedback(self):
        key=self.memory.save(self.a,"Python","lesson")["id"]
        with self.assertRaises(ValueError):self.memory.rate(self.a,key,"run",True,set())
        with self.assertRaises(ValueError):self.memory.rate(self.b,key,"run",True,{key})
    def test_delete_scope(self):
        key=self.memory.save(self.a,"Python","lesson")["id"]
        self.memory.delete(self.b,key)
        self.assertEqual(len(self.memory.list(self.a)),1)
        self.memory.delete(self.a,key)
        self.assertEqual(self.memory.list(self.a),[])
    def test_input_bounds(self):
        with self.assertRaises(ValueError):self.memory.save(self.a,"","lesson")
        with self.assertRaises(ValueError):self.memory.save(self.a,"title","x"*601)
    def test_agent_opt_in(self):
        self.memory.save(self.a,"Python tests","Check actual test count.")
        agents=Agents()
        r=agents.start(self.projects,"alpha","Python tests",experiences=self.memory)
        self.assertEqual(r["experiences"],[])
        r=agents.start(self.projects,"alpha","Python tests",experiences=self.memory,use_experiences=True)
        self.assertEqual(len(r["experiences"]),1)
        prompt=agents.get(r["id"]).prompt()
        self.assertIn("historical_lessons",json.loads(prompt[1]["content"]))
        self.assertIn("not current facts",prompt[0]["content"])
if __name__=="__main__":unittest.main()
