import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from workspace_engine import Workspaces
from agent_runtime import Agents
from edits import Plans

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base=Path(temp.name).resolve()
        self.data=base/"data";self.data.mkdir()
        self.install=base/"install";self.install.mkdir()
        self.root=self.data/"projects";self.root.mkdir()
        self.project=base/"external project";self.project.mkdir()
        self.other=base/"other";self.other.mkdir()
        self.registry=Workspaces(self.root,self.data,self.install)
    def pick(self,path):
        with patch("workspace_engine.native_pick",return_value=str(path)):
            return self.registry.pick(True)["id"]
    def test_select_external_no_git_and_edit(self):
        ident=self.pick(self.project)
        agents=Agents()
        view=agents.start(*self.registry.args(ident),"Create code")
        run=agents.get(view["id"])
        run.execute({"action":"plan","steps":["Create code"]})
        run.execute({"action":"edit","path":"sample.py","content":"print(42)\n"})
        self.assertFalse((self.project/"sample.py").exists())
        run.decide(run.view()["approval"]["decision"],True)
        self.assertEqual((self.project/"sample.py").read_text(),"print(42)\n")
        self.assertFalse((self.root/"sample.py").exists())
    def test_raw_absolute_path_rejected(self):
        with self.assertRaises(ValueError):self.registry.resolve(str(self.project))
    def test_no_consent_no_picker(self):
        with patch("workspace_engine.native_pick") as picker:
            with self.assertRaises(ValueError):self.registry.pick()
            picker.assert_not_called()
    def test_cancel_no_authorization(self):
        with patch("workspace_engine.native_pick",return_value=None):
            self.assertTrue(self.registry.pick(True)["cancelled"])
        self.assertEqual(len(self.registry.rows()),1)
    def test_session_id_not_reusable_after_restart(self):
        ident=self.pick(self.project)
        with self.assertRaises(ValueError):Workspaces(self.root,self.data,self.install).resolve(ident)
    def test_recent_requires_new_native_authorization(self):
        with patch("workspace_engine.native_pick",return_value=str(self.project)):
            ident=self.registry.pick(True,True)["id"]
        fresh=Workspaces(self.root,self.data,self.install)
        self.assertEqual(fresh.recents(),[{"id":ident,"label":str(self.project)}])
        with self.assertRaises(ValueError):fresh.resolve(ident)
        with patch("workspace_engine.native_pick",return_value=str(self.project)) as picker:
            self.assertEqual(fresh.pick(True,recent=ident)["id"],ident)
            self.assertEqual(picker.call_args.args[1],self.project)
        self.assertEqual(fresh.resolve(ident),self.project)
        fresh.forget(ident,True)
        self.assertEqual(fresh.recents(),[])
        self.assertEqual(fresh.resolve(ident),self.project)
    def test_opt_out_does_not_save_path(self):
        ident=self.pick(self.project)
        self.assertFalse((self.data/"workspace-recents.sqlite3").exists())
        fresh=Workspaces(self.root,self.data,self.install)
        with patch("workspace_engine.native_pick",return_value=str(self.project)):
            self.assertEqual(fresh.pick(True)["id"],ident)
    def test_deduplicate(self):
        self.assertEqual(self.pick(self.project),self.pick(self.project))
    def test_protected_folders(self):
        for p in (self.data,self.install,self.data.parent,Path(self.data.anchor)):
            with self.assertRaises(ValueError):self.pick(p)
    def test_old_approval_cannot_redirect(self):
        a,b=self.pick(self.project),self.pick(self.other)
        plans=Plans();review=plans.propose(self.registry.resolve(a),"file.py","x=1")
        with self.assertRaises(ValueError):plans.approve(self.registry.resolve(b),review["token"])
        self.assertFalse((self.other/"file.py").exists())
        self.assertFalse((self.project/"file.py").exists())
    def test_qa_metadata_selected_workspace(self):
        (self.project/"AGENTS.md").write_text("Local project")
        ident=self.pick(self.project)
        self.assertIn(ident,self.registry.qa_projects())
    def test_legacy_projects(self):
        (self.root/"example").mkdir()
        self.assertEqual(self.registry.resolve("example"),self.root/"example")
        self.assertEqual(self.registry.resolve("."),self.root)

if __name__=="__main__":
    unittest.main()
