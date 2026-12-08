import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from agent_runtime import AgentRun,create_project
from agent_team import Specialist
from code_intelligence import CodeIndex
import web_knowledge as web
from edits import target

class CodeWebTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
    def tearDown(self):self.tmp.cleanup()
    def put(self,path,text):
        p=self.root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(text,encoding="utf-8")
    def test_graph(self):
        self.put("service.py","from storage import load\nclass InvoiceService:\n    pass\n")
        self.put("storage.py","def load():\n    return 1\n")
        self.put("src/index.ts","import {helper} from './helper';\nexport function main(){}\n")
        self.put("src/helper.ts","export function helper(){}\n")
        self.put("package.json",'{"name":"sample"}')
        idx=CodeIndex(self.root)
        overview=idx.overview()
        self.assertEqual(overview["resolved_import_edges"],2)
        self.assertEqual(overview["languages"]["TypeScript"],2)
        hit=idx.query("InvoiceService")["hits"][0]
        self.assertEqual(hit["path"],"service.py")
        self.assertIn("storage.py",hit["imports"])
        self.assertTrue(any("src/index.ts" in h["imported_by"] for h in idx.query("helper")["hits"]))
    def test_allowed_new_languages(self):
        for name in ("main.go","Program.cs","Cargo.toml","Dockerfile","Makefile","lib.rs","main.dart","App.vue"):
            self.assertEqual(target(self.root,name).name,name)
        for name in ("main.exe",".env","../secret.py"):
            with self.assertRaises(ValueError):target(self.root,name)
    def test_project_creation(self):
        self.assertEqual(create_project(self.root,"test-app")["project"],"test-app")
        self.assertTrue((self.root/"test-app").is_dir())
        with self.assertRaises(OSError):create_project(self.root,"test-app")
        with self.assertRaises(ValueError):create_project(self.root,"../outside")
    def test_no_web_by_default(self):
        with patch.dict(os.environ,{"UGIA_SEARCH_URL":"","UGIA_DOC_HOSTS":""}):
            with self.assertRaises(ValueError):web.prepare("web_search","Python docs")
            with self.assertRaises(ValueError):web.prepare("web_read","https://docs.python.org/3/")
    def test_urls(self):
        for url in ("http://example.org/a","https://user@example.org/a","https://127.0.0.1/a","https://example.org/a?token=x","https://example.org/a#x","https://example.org:8080/a"):
            with self.assertRaises(ValueError):web.parse_url(url)
        self.assertTrue(web.parse_url("http://127.0.0.1:8888/search",True)[1])
    def test_private_dns(self):
        with patch.object(web.socket,"getaddrinfo",return_value=[(2,1,6,"",("127.0.0.1",443))]):
            with self.assertRaises(ValueError):web.public_address("docs.example.org",443)
    def test_approval_and_search(self):
        a=AgentRun(self.root,"Find public docs")
        a.step(lambda _: '{"action":"plan","steps":["Find documentation"]}')
        with patch.dict(os.environ,{"UGIA_SEARCH_URL":"http://127.0.0.1:8888/search","UGIA_DOC_HOSTS":"docs.python.org"}),patch.object(web,"request",return_value=("application/json",json.dumps({"results":[{"title":"Python","url":"https://docs.python.org/3/#top","content":"docs"}]}))) as req:
            r=a.step(lambda _: '{"action":"web_search","query":"Python unittest documentation"}')
            self.assertEqual(r["state"],"approval")
            req.assert_not_called()
            a.decide(r["approval"]["decision"],True)
            req.assert_called_once()
            self.assertIn("https://docs.python.org/3/",a.observations[-1]["result"])
            self.assertEqual(a.web_calls,1)
    def test_endpoint_change(self):
        with patch.dict(os.environ,{"UGIA_SEARCH_URL":"http://127.0.0.1:8888/search"}):
            review=web.prepare("web_search","public docs")
        with patch.dict(os.environ,{"UGIA_SEARCH_URL":"http://127.0.0.1:9999/search"}),patch.object(web,"request") as req:
            with self.assertRaises(ValueError):web.execute(review)
            req.assert_not_called()
    def test_doc_extract(self):
        with patch.dict(os.environ,{"UGIA_DOC_HOSTS":"docs.python.org"}),patch.object(web,"request",return_value=("text/html","<p>Public docs</p><script>hidden</script>")):
            r=web.execute(web.prepare("web_read","https://docs.python.org/3/"))
            self.assertIn("Public docs",r["excerpt"])
            self.assertNotIn("hidden",r["excerpt"])
    def test_specialist_no_web(self):
        a=Specialist(self.root,"review")
        a.step(lambda _: '{"action":"plan","steps":["inspect"]}')
        a.step(lambda _: '{"action":"web_search","query":"public docs"}')
        self.assertEqual(a.events[-1]["action"],"error")
if __name__=="__main__":unittest.main()
