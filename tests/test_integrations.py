import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from adaptive_engine import AdaptiveAdmission
from code_intelligence import CodeIndex
from context_engine import suggest_skills
from integration_setup import graph_config
import web_knowledge as web

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
    def tearDown(self):self.tmp.cleanup()
    def test_incremental_parse_and_impact(self):
        (self.root/"a.py").write_text("def hello(): pass")
        (self.root/"b.py").write_text("from a import hello")
        (self.root/"tests").mkdir()
        (self.root/"tests"/"test_a.py").write_text("from a import hello")
        index=CodeIndex(self.root)
        self.assertIn("b.py",index.impact("a.py")["possible_dependents"])
        self.assertIn("tests/test_a.py",index.impact("a.py")["test_candidates"])
        index.refresh()
        self.assertEqual(index.reused,3)
        (self.root/"a.py").write_text("def goodbye(): pass")
        index.refresh()
        self.assertEqual(index.reused,2)
        self.assertEqual(index.query("goodbye")["hits"][0]["path"],"a.py")
    def test_admission(self):
        a=AdaptiveAdmission()
        self.assertEqual(a.choose(2,2),2)
        for _ in range(2):a.observe(2,2,200,40,2)
        self.assertEqual(a.choose(2,2),1)
        for _ in range(2):a.observe(1,2,200,40,4)
        self.assertEqual(a.choose(2,2),2)
        self.assertEqual(a.choose(1,2),1)
    def test_skill_suggestions(self):
        p=self.root/".claude"/"skills"/"python";p.mkdir(parents=True)
        (p/"SKILL.md").write_text("---\nname: python\ndescription: Python tests\n---\nTest")
        self.assertEqual(suggest_skills(self.root,"Python tests")["matches"][0]["name"],"python")
        self.assertEqual(suggest_skills(self.root,"Rust")["matches"],[])
    def test_pin(self):
        p=self.root/"fixture.exe";p.write_bytes(b"fixture")
        digest=hashlib.sha256(b"fixture").hexdigest()
        self.assertEqual(graph_config(str(p),digest)["mcpServers"]["codebase-memory"]["ugia_sha256"],digest)
        with self.assertRaises(ValueError):graph_config(str(p),"0"*64)
    def test_firecrawl_config_review(self):
        with patch.dict(os.environ,{"UGIA_DOC_HOSTS":"docs.python.org","UGIA_FIRECRAWL_PORT":"3002"}):
            review=web.prepare("web_read","https://docs.python.org/3/")
            self.assertEqual(review["firecrawl_port"],3002)
            with patch.object(web,"firecrawl_read",return_value={"excerpt":"test"}) as read:
                web.execute(review);read.assert_called_once()
            with patch.dict(os.environ,{"UGIA_FIRECRAWL_PORT":"3003"}):
                with self.assertRaises(ValueError):web.execute(review)
    def test_document_reuse(self):
        docs={"https://example.org/python":{"excerpt":"Python unittest"}}
        self.assertEqual(len(web.lookup(docs,"Python")["results"]),1)
        self.assertEqual(web.lookup(docs,"Rust")["results"],[])
if __name__=="__main__":unittest.main()
