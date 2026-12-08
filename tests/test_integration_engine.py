from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import integration_engine as i
import worktree_engine as w

@unittest.skipUnless(shutil.which("git"),"Local Git required")
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base=Path(temp.name).resolve()
        self.root=base/"project";self.root.mkdir()
        self.area=base/"spaces";self.area.mkdir()
        self.git("init")
        self.git("config","user.name","UGIA fixture")
        self.git("config","user.email","fixture@example.invalid")
        self.git("config","core.autocrlf","false")
        (self.root/"sample.py").write_bytes(b"VALUE=1\n")
        self.git("add","sample.py");self.git("commit","-m","fixture")
        self.a=w.create(self.root,self.area,True)
        self.b=w.create(self.root,self.area,True)
        (Path(self.a["checkout"])/"sample.py").write_bytes(b"VALUE=2\n")
        (Path(self.b["checkout"])/"test.py").write_bytes(b"assert True\n")
        self.assign=[{"id":self.a["id"],"paths":["sample.py"]},{"id":self.b["id"],"paths":["test.py"]}]
    def git(self,*args):
        return subprocess.run(["git","-C",str(self.root),*args],check=True,capture_output=True)
    def preview(self):
        return i.preview(self.root,self.area,self.assign)
    def stage(self):
        return i.stage(self.root,self.area,self.assign,self.preview()["review_sha256"],True)
    def test_preview_includes_new_content(self):
        view=self.preview()
        self.assertEqual(len(view["changes"]),2)
        self.assertIn("+VALUE=2",view["changes"][0]["diff"])
        self.assertIn("assert True",view["changes"][1]["content"])
        self.assertEqual(view["changes"][1]["operation"],"create")
    def test_combines_only_in_candidate(self):
        result=self.stage()
        dest=Path(result["checkout"])
        self.assertEqual((dest/"sample.py").read_bytes(),b"VALUE=2\n")
        self.assertEqual((dest/"test.py").read_bytes(),b"assert True\n")
        self.assertEqual((self.root/"sample.py").read_bytes(),b"VALUE=1\n")
        self.assertFalse((self.root/"test.py").exists())
        self.assertFalse(result["integrated_into_source"])
        self.assertEqual(i.candidate(self.root,self.area,result["id"])[0],dest)
    def test_stale_review_refused(self):
        old=self.preview()["review_sha256"]
        (Path(self.a["checkout"])/"sample.py").write_bytes(b"VALUE=3\n")
        with self.assertRaises(ValueError):i.stage(self.root,self.area,self.assign,old,True)
        self.assertEqual(len(list(self.area.iterdir())),2)
    def test_no_approval_no_stage(self):
        with self.assertRaises(ValueError):i.stage(self.root,self.area,self.assign,self.preview()["review_sha256"])
    def test_overlap_rejected(self):
        self.assign[1]["paths"]=["SAMPLE.py"]
        with self.assertRaises(ValueError):self.preview()
    def test_outside_change_rejected(self):
        (Path(self.a["checkout"])/"outside.py").write_bytes(b"x=1")
        with self.assertRaises(ValueError):self.preview()
    def test_delete_rejected(self):
        (Path(self.a["checkout"])/"sample.py").unlink()
        with self.assertRaises(ValueError):self.preview()
    def test_source_dirty_rejected(self):
        (self.root/"sample.py").write_bytes(b"VALUE=4\n")
        with self.assertRaises(ValueError):self.preview()
    def test_candidate_changed_before_validation_rejected(self):
        staged=self.stage()
        (Path(staged["checkout"])/"sample.py").write_bytes(b"VALUE=5\n")
        with patch.object(i.b,"execute") as execute:
            with self.assertRaises(ValueError):i.execute_validation(self.root,self.area,staged["id"],{},True)
            execute.assert_not_called()
    def test_build_approval_and_delegation(self):
        staged=self.stage()
        with patch.object(i.b,"prepare",return_value={"token":"opaque","profile":"python-test","digest":"x"}),patch.object(i.b,"execute",return_value={"exit_code":0}) as execute:
            review,public=i.prepare_validation(self.root,self.area,staged["id"],"python-test")
            self.assertNotIn("token",public["build_review"])
            with self.assertRaises(ValueError):i.execute_validation(self.root,self.area,staged["id"],review)
            execute.assert_not_called()
            result=i.execute_validation(self.root,self.area,staged["id"],review,True)
            execute.assert_called_once()
            self.assertFalse(result["integrated_into_source"])

if __name__=="__main__":
    unittest.main()
