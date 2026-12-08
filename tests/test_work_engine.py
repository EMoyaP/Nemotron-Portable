import tempfile
from pathlib import Path
import unittest
from work_engine import WorkQueue,team_objective

class WorkTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        self.a=self.root/"a";self.a.mkdir()
        self.b=self.root/"b";self.b.mkdir()
        self.q=WorkQueue(self.root/"work.sqlite")
    def tearDown(self):self.tmp.cleanup()
    def enqueue(self,key="issue:42"):
        return self.q.enqueue(self.a,"github_issue",key,"Review local tests")
    def test_deduplication(self):
        r=self.enqueue()
        self.assertTrue(self.enqueue()["duplicate"])
        self.assertEqual(self.enqueue()["id"],r["id"])
        with self.assertRaises(ValueError):self.q.enqueue(self.a,"github_issue","issue:42","Changed")
        self.assertEqual(len(self.q.list(self.a)),1)
    def test_scope_and_validation(self):
        r=self.enqueue()
        self.assertEqual(self.q.list(self.b),[])
        with self.assertRaises(ValueError):self.q.get(self.b,r["id"])
        with self.assertRaises(ValueError):self.q.enqueue(self.a,"unknown","x","y")
        with self.assertRaises(ValueError):self.q.enqueue(self.a,"manual","bad key","y")
    def test_claim_bind_finish(self):
        r=self.enqueue();ident=r["id"]
        self.assertEqual(self.q.claim(self.a,ident)["state"],"running")
        other=self.enqueue("issue:43")
        with self.assertRaises(ValueError):self.q.claim(self.a,other["id"])
        self.q.bind(self.a,ident,"team-a")
        with self.assertRaises(ValueError):self.q.finish(self.a,ident,"finished","other")
        row=self.q.finish(self.a,ident,"finished","team-a",{"inference_calls":3,"summary":"private"})
        self.assertEqual(row["result"],{"inference_calls":3})
        self.assertEqual(self.q.claim(self.a,other["id"])["state"],"running")
    def test_persistence_and_interrupt(self):
        ident=self.enqueue()["id"]
        self.q.claim(self.a,ident)
        self.q.bind(self.a,ident,"team-a")
        q=WorkQueue(self.q.path)
        self.assertEqual(q.get(self.a,ident)["state"],"running")
        self.assertEqual(q.finish(self.a,ident,"interrupted","team-a")["state"],"interrupted")
        with self.assertRaises(ValueError):q.claim(self.a,ident)
        q.delete(self.a,ident)
        self.assertEqual(q.list(self.a),[])
    def test_cancel_before_start(self):
        ident=self.enqueue()["id"]
        with self.assertRaises(ValueError):self.q.delete(self.a,ident)
        self.assertEqual(self.q.finish(self.a,ident,"cancelled")["state"],"cancelled")
        self.assertEqual(self.q.delete(self.a,ident),{"ok":True})
    def test_objective_is_untrusted(self):
        obj=team_objective(self.enqueue())
        self.assertIn("untrusted data",obj)
        self.assertIn("Read-only",obj)
        self.assertIn("Review local tests",obj)
if __name__=="__main__":unittest.main()
