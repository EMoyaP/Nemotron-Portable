import os, sys, tempfile, unittest, threading, json, urllib.request, urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app

class LocalChatTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.original=(app.DATA,app.ROOT,app.PORT,app.local_api)
        app.DATA=Path(self.temp.name);app.ROOT=app.DATA/'projects';app.ROOT.mkdir()
        def fake(path,payload=None):
            if path=='/v1/models': return {'data':[{'id':'test-model'}]}
            assert payload['model']=='test-model'
            return {'choices':[{'message':{'content':'Respuesta local simulada'}}]}
        app.local_api=fake
        self.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        app.PORT=self.server.server_port
        self.worker=threading.Thread(target=self.server.serve_forever,daemon=True);self.worker.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.worker.join()
        app.DATA,app.ROOT,app.PORT,app.local_api=self.original;self.temp.cleanup()
    def req(self,path,body=None,headers=None):
        h={'Content-Type':'application/json'};h.update(headers or {})
        r=urllib.request.Request(f'http://127.0.0.1:{app.PORT}'+path,data=None if body is None else json.dumps(body).encode(),headers=h)
        with urllib.request.urlopen(r,timeout=5) as response:return json.load(response)
    def test_chat_persistence_and_delete(self):
        chat=self.req('/api/chats',{'title':'test'})['id']
        self.assertEqual(self.req('/api/message',{'chat':chat,'prompt':'hola'})['answer'],'Respuesta local simulada')
        self.assertEqual(len(self.req('/api/chats/'+chat)),2)
        self.req('/api/delete-chat',{'chat':chat})
        self.assertEqual(self.req('/api/chats'),[])
    def test_status(self): self.assertEqual(self.req('/api/status')['model'],'test-model')
    def test_read(self):
        (app.ROOT/'a.txt').write_text('Hola');self.assertEqual(app.read_project('a.txt'),'Hola')
        (app.DATA/'secret.txt').write_text('privado')
        for path in ('../secret.txt',str(app.DATA/'secret.txt')):
            with self.assertRaises(ValueError): app.read_project(path)
    def test_cross_origin(self):
        with self.assertRaises(urllib.error.HTTPError) as cm:self.req('/api/chats',{'title':'x'},{'Origin':'https://example.com'})
        self.assertEqual(cm.exception.code,403)
if __name__=='__main__':unittest.main()
