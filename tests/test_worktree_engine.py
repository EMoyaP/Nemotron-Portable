import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import worktree_engine as w

@unittest.skipUnless(shutil.which("git"),"Local Git required")
class WorktreeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name).resolve()
        self.root=base/"project"
        self.area=base/"spaces"
        self.root.mkdir();self.area.mkdir()
        self.git("init")
        self.git("config","user.name","UGIA fixture")
        self.git("config","user.email","fixture@example.invalid")
        self.git("config","core.autocrlf","false")
        (self.root/"sample.py").write_bytes(b"VALUE=1\n")
        self.git("add","sample.py")
        self.git("commit","-m","fixture")
    def git(self,*args):
        return subprocess.run(["git","-C",str(self.root),*args],check=True,capture_output=True)
    def create(self):
        return w.create(self.root,self.area,True)
    def test_isolated_checkouts_and_review(self):
        a,b=self.create(),self.create()
        self.assertNotEqual(a["checkout"],b["checkout"])
        first=Path(a["checkout"])
        (first/"sample.py").write_bytes(b"VALUE=2\n")
        (first/"new.py").write_bytes(b"VALUE=3\n")
        view=w.inspect(self.root,self.area,a["id"])
        self.assertIn("+VALUE=2",view["tracked_diff"])
        self.assertIn("new.py",view["status"])
        self.assertEqual((self.root/"sample.py").read_bytes(),b"VALUE=1\n")
        self.assertEqual((Path(b["checkout"])/"sample.py").read_bytes(),b"VALUE=1\n")
        with self.assertRaises(ValueError):w.remove_clean(self.root,self.area,a["id"],True)
        self.assertTrue(w.remove_clean(self.root,self.area,b["id"],True)["removed"])
    def test_explicit_approval(self):
        with self.assertRaises(ValueError):w.create(self.root,self.area)
        self.assertEqual(list(self.area.iterdir()),[])
    def test_dirty_source(self):
        (self.root/"sample.py").write_bytes(b"VALUE=2\n")
        with self.assertRaises(ValueError):self.create()
    def test_workspace_inside_project_rejected(self):
        nested=self.root/"spaces";nested.mkdir()
        with self.assertRaises(ValueError):w.create(self.root,nested,True)
    def test_bad_id(self):
        with self.assertRaises(ValueError):w.inspect(self.root,self.area,"../outside")
    def test_config_filter_rejected(self):
        self.git("config","filter.example.clean","not-executed")
        with self.assertRaises(ValueError):self.create()
    def test_remove_requires_approval(self):
        a=self.create()
        with self.assertRaises(ValueError):w.remove_clean(self.root,self.area,a["id"])
        self.assertTrue(Path(a["checkout"]).is_dir())
    def test_ignored_files_preserved(self):
        (self.root/".gitignore").write_bytes(b"ignored.txt\n")
        self.git("add",".gitignore");self.git("commit","-m","ignore")
        a=self.create()
        (Path(a["checkout"])/"ignored.txt").write_bytes(b"keep")
        with self.assertRaises(ValueError):w.remove_clean(self.root,self.area,a["id"],True)
    def test_source_advance_flag(self):
        a=self.create()
        (self.root/"sample.py").write_bytes(b"VALUE=5\n")
        self.git("add","sample.py");self.git("commit","-m","advance")
        self.assertFalse(w.inspect(self.root,self.area,a["id"])["source_base_unchanged"])

if __name__=="__main__":
    unittest.main()
