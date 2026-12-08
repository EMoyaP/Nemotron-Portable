import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from learning_engine import Learning,make_record,recommendation

PROFILE={"slots":2,"runtime_tag":"b12973","model_hashes":["a"*64,"b"*64,"c"*64],"cpu":["CPU"],"gpu":["GPU"]}

class LearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        self.a=self.root/"a";self.a.mkdir()
        self.b=self.root/"b";self.b.mkdir()
        self.store=Learning(self.root/"learning.sqlite")
    def tearDown(self):self.tmp.cleanup()
    def team(self,mode,i,seconds=4,project=None,state="finished",suffix=""):
        return SimpleNamespace(project=project or self.a,id=f"{mode}-{i}-{suffix}",mode=mode,state=state,
            objective=f"Review case {i}",instructions="rules",count=2,
            workers=[("a","goal",SimpleNamespace(state="finished")),("b","goal",SimpleNamespace(state="finished"))],
            metrics={"wall_seconds_sum":seconds,"failures":0,"peak_concurrent":2 if mode=="auto" else 1})
    def add(self,mode,i,seconds=4,accepted=True,**kw):
        return self.store.record(self.team(mode,i,seconds,**kw),PROFILE,"qa_analysis","rev1",accepted)
    def test_paired_recommendation(self):
        for i in range(3):
            self.add("sequential",i,8);self.add("auto",i,4)
        r=self.store.recommend(self.a,PROFILE,"qa_analysis")
        self.assertEqual(r["recommended_mode"],"auto")
        self.assertEqual(r["speed_ratio"],2)
        self.assertIsNone(self.store.recommend(self.b,PROFILE,"qa_analysis")["recommended_mode"])
    def test_quality_guard(self):
        for i in range(3):
            self.add("sequential",i,8);self.add("auto",i,4)
        self.add("auto",0,1,False,suffix="failed-review")
        self.assertEqual(self.store.recommend(self.a,PROFILE,"qa_analysis")["recommended_mode"],"sequential")
    def test_not_enough_or_unmatched(self):
        for i in range(2):
            self.add("sequential",i);self.add("auto",i)
        self.assertIsNone(self.store.recommend(self.a,PROFILE,"qa_analysis")["recommended_mode"])
    def test_repeated_feedback_idempotent(self):
        self.add("auto",0);self.add("auto",0,accepted=False)
        self.assertEqual(self.store.recommend(self.a,PROFILE,"qa_analysis")["total_records"],1)
        self.store.clear(self.a)
        self.assertEqual(self.store.recommend(self.a,PROFILE,"qa_analysis")["total_records"],0)
    def test_incomplete_rejected(self):
        with self.assertRaises(ValueError):self.add("auto",0,state="failed")
    def test_profile_and_revision_separation(self):
        t=self.team("auto",0)
        with self.assertRaises(ValueError):make_record(t,{**PROFILE,"slots":1},"qa_analysis","rev1",True)
        a=make_record(t,PROFILE,"qa_analysis","rev1",True)
        b=make_record(t,PROFILE,"qa_analysis","rev2",True)
        self.assertNotEqual(a["case_key"],b["case_key"])
if __name__=="__main__":unittest.main()
