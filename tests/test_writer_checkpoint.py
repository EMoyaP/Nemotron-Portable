import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from writing_team import WritingTeams
from writer_checkpoint import Journal

TASKS=[{"role":"a","objective":"Create a","paths":["a.py"]},
       {"role":"b","objective":"Create b","paths":["b.py"]}]

@unittest.skipUnless(shutil.which("git"),"Local Git required")
class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base=Path(temp.name).resolve()
        self.root=base/"project";self.root.mkdir()
        self.data=base/"data";self.data.mkdir()
        self.git("init")
        self.git("config","user.name","UGIA fixture")
        self.git("config","user.email","fixture@example.invalid")
        self.git("config","core.autocrlf","false")
        (self.root/"sample.py").write_bytes(b"VALUE=1\n")
        self.git("add","sample.py");self.git("commit","-m","fixture")
        self.registry=WritingTeams()
    def git(self,*args):
        return subprocess.run(["git","-C",str(self.root),*args],check=True,capture_output=True)
    def start(self,persist=True):
        view=self.registry.start(self.root,self.data,"Add two files",TASKS,approved=True,persist=persist)
        return self.registry.get(view["id"])
    @staticmethod
    def model(messages,slot):
        state=json.loads(messages[1]["content"])
        name="a.py" if "Create a" in state["objective"] else "b.py"
        if not state["plan"]:return json.dumps({"action":"plan","steps":["Create assigned file"]})
        return json.dumps({"action":"edit","path":name,"content":"VALUE=2\n"})
    def pending(self):
        team=self.start()
        team.round(self.model,1);team.round(self.model,1)
        return team
    def recover(self,team):
        registry=WritingTeams()
        view=registry.resume(self.root,self.data,team.id,True)
        return registry.get(view["id"])
    def test_opt_in_only(self):
        self.start(False)
        self.assertFalse((self.data/"writer-journal.sqlite3").exists())
    def test_stable_recovery_preserves_edits_and_drops_approval(self):
        team=self.pending()
        row=team.view()["workers"][0]
        team.decide(row["id"],row["approval"]["decision"],True)
        pending=team.view()["workers"][1]
        record=Journal(self.data).get(self.root,team.id)
        self.assertNotIn(pending["approval"]["decision"],json.dumps(record))
        self.assertNotIn("VALUE=2",json.dumps(record))
        new=self.recover(team)
        self.assertEqual(new.rounds,team.rounds)
        self.assertEqual(new.workers[0][2].steps,team.workers[0][2].steps)
        self.assertEqual((new.workers[0][2].project/"a.py").read_bytes(),b"VALUE=2\n")
        self.assertIsNone(new.workers[1][2].pending)
        self.assertNotEqual(new.workers[1][2].id,pending["id"])
        self.assertEqual(new.workers[1][2].state,"ready")
        with self.assertRaises(ValueError):new.decide(pending["id"],pending["approval"]["decision"],True)
        self.assertFalse((self.root/"a.py").exists())
    def test_interrupted_decision_blocks_recovery(self):
        team=self.pending();team.begin_journal("decision")
        with self.assertRaises(ValueError):self.recover(team)
    def test_changed_assigned_file_blocks_recovery(self):
        team=self.pending()
        (team.workers[0][2].project/"a.py").write_bytes(b"other\n")
        with self.assertRaises(ValueError):self.recover(team)
    def test_dirty_source_blocks_recovery(self):
        team=self.start()
        (self.root/"sample.py").write_bytes(b"changed\n")
        with self.assertRaises(ValueError):self.recover(team)
    def test_stale_instance_cannot_begin(self):
        team=self.start();new=self.recover(team)
        with self.assertRaises(ValueError):team.round(self.model,1)
        new.round(self.model,1)
        self.assertEqual(new.rounds,1)
    def test_denial_stays_cancelled(self):
        team=self.pending()
        row=team.view()["workers"][0]
        team.decide(row["id"],row["approval"]["decision"],False)
        new=self.recover(team)
        self.assertEqual(new.workers[0][2].state,"cancelled")
    def test_explicit_delete_preserves_worktrees(self):
        team=self.start()
        team.cancel()
        with self.assertRaises(ValueError):self.registry.delete_checkpoint(self.root,self.data,team.id)
        self.assertTrue(self.registry.delete_checkpoint(self.root,self.data,team.id,True)["worktrees_retained"])
        self.assertTrue(team.workers[0][2].project.is_dir())
        self.assertEqual(self.registry.checkpoints(self.root,self.data),[])
    def test_resume_requires_consent(self):
        team=self.start()
        with self.assertRaises(ValueError):WritingTeams().resume(self.root,self.data,team.id)
if __name__=="__main__":
    unittest.main()
