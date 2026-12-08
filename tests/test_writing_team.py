import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from writing_team import WritingTeams, task_specs, Writer
from agent_team import GIB

TASKS=[{"role":"a","objective":"Create a","paths":["a.py"]},
       {"role":"b","objective":"Create b","paths":["b.py"]}]

@unittest.skipUnless(shutil.which("git"),"Local Git required")
class WritingTeamTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name).resolve()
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
    def start(self):
        view=self.registry.start(self.root,self.data,"Add two files",TASKS,approved=True)
        return self.registry.get(view["id"])
    @staticmethod
    def model(messages,slot):
        state=json.loads(messages[1]["content"])
        name="a.py" if "Create a" in state["objective"] else "b.py"
        if not state["plan"]:return json.dumps({"action":"plan","steps":["Create assigned file"]})
        if any(x["action"]=="approved_edit" for x in state["recent_observations"]):
            return json.dumps({"action":"finish","summary":"Approved edit only"})
        return json.dumps({"action":"edit","path":name,"content":"VALUE=2\n"})
    def test_rounds_require_approval_and_keep_source_unchanged(self):
        team=self.start()
        team.round(self.model,2,16*GIB)
        view=team.round(self.model,2,16*GIB)
        self.assertEqual([x["state"] for x in view["workers"]],["approval","approval"])
        for row,(_,_,run) in zip(view["workers"],team.workers):
            self.assertFalse((run.project/row["assigned_paths"][0]).exists())
            team.decide(row["id"],row["approval"]["decision"],True)
        view=team.round(self.model,2,16*GIB)
        self.assertEqual(view["state"],"finished")
        a,b=[run.project for _,_,run in team.workers]
        self.assertTrue((a/"a.py").is_file());self.assertFalse((a/"b.py").exists())
        self.assertTrue((b/"b.py").is_file());self.assertFalse((b/"a.py").exists())
        self.assertFalse((self.root/"a.py").exists());self.assertFalse((self.root/"b.py").exists())
        report=team.review()
        self.assertFalse(report["integrated"])
        self.assertEqual(report["same_path_conflicts"],[])
        self.assertEqual([r["changed_paths"] for r in report["worktrees"]],[["a.py"],["b.py"]])
        self.assertLessEqual(view["metrics"]["peak_concurrent"],2)
    def test_duplicate_paths_casefold_rejected(self):
        with self.assertRaises(ValueError):
            task_specs(self.root,[TASKS[0],{"role":"b","objective":"same","paths":["A.py"]}])
    def test_parent_path_overlap_rejected(self):
        with self.assertRaises(ValueError):
            task_specs(self.root,[TASKS[0],{"role":"b","objective":"nested","paths":["a.py/b.py"]}])
    def test_approval_needed_for_creation(self):
        with self.assertRaises(ValueError):self.registry.start(self.root,self.data,"task",TASKS)
        self.assertEqual(list(self.data.iterdir()),[])
    def test_writer_cannot_edit_other_file_or_use_remote_tool(self):
        team=self.start()
        run=team.workers[0][2]
        run.execute({"action":"plan","steps":["change"]})
        for action in ({"action":"edit","path":"b.py","content":"bad"},
                       {"action":"web_search","query":"x"},{"action":"build","profile":"python-test"}):
            with self.assertRaises(ValueError):run.execute(action)
        self.assertEqual(run.state,"ready")
    def test_source_change_blocks_approval(self):
        team=self.start()
        team.round(self.model,1,16*GIB);view=team.round(self.model,1,16*GIB)
        row=view["workers"][0]
        (self.root/"sample.py").write_bytes(b"VALUE=4\n")
        with self.assertRaises(ValueError):team.decide(row["id"],row["approval"]["decision"],True)
        self.assertFalse((team.workers[0][2].project/"a.py").exists())
        team.cancel()
    def test_out_of_scope_external_change_blocks_round(self):
        team=self.start()
        run=team.workers[0][2]
        (run.project/"outside.py").write_bytes(b"VALUE=0\n")
        with self.assertRaises(ValueError):team.round(self.model,1,16*GIB)
        team.cancel()
        self.assertEqual(team.review()["worktrees"][0]["unexpected_paths"],["outside.py"])
    def test_rejection_and_wrong_token(self):
        team=self.start()
        team.round(self.model,1,16*GIB);view=team.round(self.model,1,16*GIB)
        row=view["workers"][0]
        with self.assertRaises(ValueError):team.decide(row["id"],"wrong",True)
        team.decide(row["id"],row["approval"]["decision"],False)
        self.assertEqual(team.workers[0][2].state,"cancelled")
        self.assertFalse((team.workers[0][2].project/"a.py").exists())
        team.cancel()
    def test_conflicts_detected_on_review(self):
        team=self.start()
        for _,_,run in team.workers:(run.project/"collision.py").write_bytes(b"x=1\n")
        team.cancel()
        self.assertEqual(team.review()["same_path_conflicts"],[{"path":"collision.py","roles":["a","b"]}])

if __name__=="__main__":
    unittest.main()
