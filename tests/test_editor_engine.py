import tempfile
from pathlib import Path
import unittest
from edits import Plans
import editor_engine as editor
from explorer_engine import preview

class EditorTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.plans=Plans()
        self.file=self.root/"main.py"
        self.file.write_bytes(b"before\n")
    def prepare(self,content="after\n"):
        return editor.prepare(self.plans,self.root,"main.py",content,preview(self.root,"main.py")["sha256"])
    def test_review_and_save(self):
        p=self.prepare()
        self.assertIn("+after",p["diff"])
        self.assertEqual(self.file.read_bytes(),b"before\n")
        self.plans.approve(self.root,p["token"])
        self.assertEqual(self.file.read_bytes(),b"after\n")
        with self.assertRaises(ValueError):self.plans.approve(self.root,p["token"])
    def test_stale_before_review(self):
        h=preview(self.root,"main.py")["sha256"]
        self.file.write_text("external")
        with self.assertRaises(ValueError):editor.prepare(self.plans,self.root,"main.py","after",h)
        self.assertEqual(self.file.read_text(),"external")
    def test_stale_after_review(self):
        p=self.prepare()
        self.file.write_text("external")
        with self.assertRaises(ValueError):self.plans.approve(self.root,p["token"])
        self.assertEqual(self.file.read_text(),"external")
    def test_create_nested_and_empty(self):
        p=editor.prepare(self.plans,self.root,"src/new.py","",None)
        self.assertFalse((self.root/"src").exists())
        self.plans.approve(self.root,p["token"])
        self.assertEqual((self.root/"src"/"new.py").read_bytes(),b"")
    def test_create_existing_denied(self):
        with self.assertRaises(ValueError):editor.prepare(self.plans,self.root,"main.py","new",None)
    def test_cancel(self):
        p=self.prepare()
        self.plans.cancel(p["token"])
        with self.assertRaises(ValueError):self.plans.approve(self.root,p["token"])
        self.assertEqual(self.file.read_bytes(),b"before\n")
    def test_paths_and_hash(self):
        for path in ("../a.py",".env","node_modules/a.js","target/new.py","credentials.json"):
            with self.assertRaises(ValueError):editor.prepare(self.plans,self.root,path,"x",None)
        with self.assertRaises(ValueError):editor.prepare(self.plans,self.root,"main.py","x","invalid")
    def test_crlf_preserved(self):
        self.file.write_bytes(b"before\r\n")
        p=self.prepare("after\r\n")
        self.plans.approve(self.root,p["token"])
        self.assertEqual(self.file.read_bytes(),b"after\r\n")
    def test_hardlink_rejected(self):
        import os
        try:os.link(self.file,self.root/"alias.py")
        except OSError:self.skipTest("Hardlinks not available")
        with self.assertRaises(ValueError):editor.prepare(self.plans,self.root,"main.py","new","a"*64)
if __name__=="__main__":unittest.main()
