import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import explorer_engine as e

class ExplorerTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        (self.root/"src").mkdir()
        (self.root/"src"/"main.py").write_bytes(b"print(42)\n")
        (self.root/"README.md").write_bytes(b"test")
        (self.root/".env").write_text("private")
        (self.root/"credentials.json").write_text("private")
        (self.root/"node_modules").mkdir()
        (self.root/"node_modules"/"main.py").write_text("private")
    def test_listing(self):
        self.assertEqual([x["name"] for x in e.listing(self.root)["entries"]],["src","README.md"])
        self.assertEqual(e.listing(self.root,"src")["entries"][0]["path"],"src/main.py")
    def test_search(self):
        self.assertEqual([x["path"] for x in e.search(self.root,"MAIN")["entries"]],["src/main.py"])
    def test_preview(self):
        row=e.preview(self.root,"src/main.py")
        self.assertEqual(row["content"],"print(42)\n")
        self.assertEqual(row["lines"],1)
        self.assertEqual(len(row["sha256"]),64)
    def test_invalid_paths(self):
        for p in ("../","/","node_modules",".git","src/..","src\\.."):
            with self.assertRaises(ValueError):e.listing(self.root,p)
        for p in ("../a.py",".env","credentials.json","node_modules/main.py"):
            with self.assertRaises(ValueError):e.preview(self.root,p)
    def test_binary_and_oversize(self):
        (self.root/"bad.py").write_bytes(b"\x00")
        (self.root/"large.py").write_bytes(b"x"*(e.MAX_BYTES+1))
        for p in ("bad.py","large.py"):
            with self.assertRaises(ValueError):e.preview(self.root,p)
    def test_limit_reported(self):
        with patch.object(e,"MAX_SCAN",1):
            self.assertTrue(e.listing(self.root)["limited"])
            self.assertTrue(e.search(self.root,"main")["limited"])
    def test_symlink(self):
        try:(self.root/"linked.py").symlink_to(self.root/"src"/"main.py")
        except OSError:self.skipTest("Symlink creation unavailable")
        self.assertNotIn("linked.py",[x["name"] for x in e.listing(self.root)["entries"]])
        with self.assertRaises(ValueError):e.preview(self.root,"linked.py")
    def test_no_mutations(self):
        before=(self.root/"src"/"main.py").read_bytes()
        e.listing(self.root);e.search(self.root,"main");e.preview(self.root,"src/main.py")
        self.assertEqual((self.root/"src"/"main.py").read_bytes(),before)
if __name__=="__main__":unittest.main()
