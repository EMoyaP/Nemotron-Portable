import tempfile, unittest, os, sys, json, io
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
class TestLocal(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.old=(app.DATA,app.ROOT,app.WORKSPACES); app.DATA=Path(self.temp.name); app.ROOT=app.DATA/'projects'; app.ROOT.mkdir(); app.WORKSPACES=app.Workspaces(app.ROOT,app.DATA,app.BASE)
    def tearDown(self):
        app.DATA,app.ROOT,app.WORKSPACES=self.old; self.temp.cleanup()
    def test_db(self):
        with app.db() as c:
            c.execute('INSERT INTO chats(id,title) VALUES(?,?)',('1','Test'))
            self.assertEqual(c.execute('SELECT title FROM chats').fetchone()[0],'Test')
    def test_project_read(self):
        (app.ROOT/'file.txt').write_text('Hola'); self.assertEqual(app.read_project('file.txt'),'Hola')
    def test_traversal(self):
        (app.DATA/'secret.txt').write_text('private')
        with self.assertRaises(ValueError): app.read_project('../secret.txt')
    def test_sensitive_and_excluded_paths(self):
        for name in ("credentials.json","password.txt","token.json"):
            (app.ROOT/name).write_text("private")
            with self.assertRaises(ValueError):app.read_project(name)
        (app.ROOT/"node_modules").mkdir()
        (app.ROOT/"node_modules"/"a.js").write_text("private")
        with self.assertRaises(ValueError):app.read_project("node_modules/a.js")
    def test_token_budget(self):
        def api(path,body,port):
            return {"prompt":"formatted"} if path=="/apply-template" else {"tokens":[0]*1000}
        self.assertEqual(app.text_budget([],2048,4096,api,8080),792)
        with self.assertRaises(ValueError):app.text_budget([],1200,4096,api,8080)
        with self.assertRaises(ValueError):app.text_budget([],None,4096,api,8080)
    def test_truncated_action(self):
        with self.assertRaises(ValueError):app.action_content({"choices":[{"finish_reason":"length","message":{"content":"{}"}}]})
        self.assertEqual(app.action_content({"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}),"{}")
    def test_project_scoped_http_routes(self):
        # Exercise the actual POST routing without opening sockets.
        class Fake:
            path=""
            def trusted(self):return True
            def respond(self,status,payload):return status,payload
        for route,store_name in (("documents","DOCUMENTS"),("experience","EXPERIENCES"),("skills","SKILLS")):
            fake=Fake()
            fake.path="/api/"+route+("/catalog" if route=="skills" else "/list")
            data=json.dumps({"project":"."}).encode()
            fake.headers={"Content-Type":"application/json","Content-Length":str(len(data))}
            fake.rfile=io.BytesIO(data)
            with patch.object(app,store_name) as store:
                store.list.return_value=[]
                store.catalog.return_value={"skills":[]}
                status,_=app.Handler._do_POST(fake)
                self.assertEqual(status,200)
    def test_hidden(self):
        (app.ROOT/'.env').write_text('secret')
        with self.assertRaises(ValueError): app.read_project('.env')
if __name__=='__main__': unittest.main()
