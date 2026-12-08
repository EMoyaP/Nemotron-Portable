import tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from edits import Plans
class EditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name).resolve();self.plans=Plans()
    def tearDown(self):self.tmp.cleanup()
    def test_confirm(self):
        p=self.root/"test.py";p.write_text("before")
        plan=self.plans.propose(self.root,"test.py","after")
        self.assertEqual(p.read_text(),"before")
        self.plans.approve(self.root,plan["token"])
        self.assertEqual(p.read_text(),"after")
        with self.assertRaises(ValueError):self.plans.approve(self.root,plan["token"])
    def test_stale(self):
        p=self.root/"test.py";p.write_text("before")
        plan=self.plans.propose(self.root,"test.py","after")
        p.write_text("changed")
        with self.assertRaises(ValueError):self.plans.approve(self.root,plan["token"])
        self.assertEqual(p.read_text(),"changed")
    def test_create(self):
        plan=self.plans.propose(self.root,"src/a.txt","new")
        self.assertFalse((self.root/"src").exists())
        self.plans.approve(self.root,plan["token"])
        self.assertEqual((self.root/"src/a.txt").read_text(),"new")
    def test_invalid_paths(self):
        for p in ("../a.txt","/a.txt","C:/a.txt",".git/a.txt","a.exe","dir/CON.txt","a.txt:secret"):
            with self.assertRaises(ValueError):self.plans.propose(self.root,p,"test")
    def test_sensitive_write_denied(self):
        for path in ("credentials.json","password.txt","node_modules/a.js","secrets/key.txt","dist/generated.js"):
            with self.assertRaises(ValueError):self.plans.propose(self.root,path,"private")
    def test_cancel(self):
        plan=self.plans.propose(self.root,"a.txt","new")
        self.plans.cancel(plan["token"])
        with self.assertRaises(ValueError):self.plans.approve(self.root,plan["token"])
        self.assertFalse((self.root/"a.txt").exists())
    def test_selected_file(self):
        with self.assertRaises(ValueError):self.plans.propose(self.root,"b.txt","new","a.txt")
if __name__=="__main__":unittest.main()
