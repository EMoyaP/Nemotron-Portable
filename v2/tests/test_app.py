import tempfile, unittest, os, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
class TestLocal(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.old=(app.DATA,app.ROOT); app.DATA=Path(self.temp.name); app.ROOT=app.DATA/'projects'; app.ROOT.mkdir()
    def tearDown(self):
        app.DATA,app.ROOT=self.old; self.temp.cleanup()
    def test_db(self):
        with app.db() as c:
            c.execute('INSERT INTO chats(id,title) VALUES(?,?)',('1','Test'))
            self.assertEqual(c.execute('SELECT title FROM chats').fetchone()[0],'Test')
    def test_project_read(self):
        (app.ROOT/'file.txt').write_text('Hola'); self.assertEqual(app.read_project('file.txt'),'Hola')
    def test_traversal(self):
        (app.DATA/'secret.txt').write_text('private')
        with self.assertRaises(ValueError): app.read_project('../secret.txt')
    def test_hidden(self):
        (app.ROOT/'.env').write_text('secret')
        with self.assertRaises(ValueError): app.read_project('.env')
if __name__=='__main__': unittest.main()
