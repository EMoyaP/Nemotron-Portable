import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from document_memory import Documents,fingerprint,TTL,STALE
from agent_runtime import Agents,AgentRun
import web_knowledge as web

class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        self.projects=self.root/"projects"
        self.a=self.projects/"alpha";self.a.mkdir(parents=True)
        self.b=self.projects/"beta";self.b.mkdir()
        self.store=Documents(self.root/"docs.sqlite3")
    def tearDown(self):self.tmp.cleanup()
    def doc(self,excerpt="Python unittest test discovery",url="https://docs.python.org/3/library/unittest.html",age=0):
        return {"url":url,"excerpt":excerpt,"fetched_at":int(time.time())-age,"reader":"direct","truncated":True}
    def save(self,doc=None):
        d=doc or self.doc()
        return self.store.save(self.a,d,fingerprint(d))
    def test_scope_and_no_database_before_save(self):
        self.assertEqual(self.store.list(self.a),[])
        self.assertFalse(self.store.path.exists())
        key=self.save()["id"]
        self.assertEqual(len(self.store.retrieve(self.a,"Python")),1)
        self.assertEqual(self.store.retrieve(self.b,"Python"),[])
        with self.assertRaises(ValueError):self.store.read(self.b,key)
        self.store.delete(self.b,key)
        self.assertEqual(self.store.read(self.a,key)["url"],self.doc()["url"])
    def test_fingerprint_validation_and_update(self):
        d=self.doc()
        with self.assertRaises(ValueError):self.store.save(self.a,d,"bad")
        old=self.save(d)
        d["excerpt"]="Python unittest skip"
        new=self.save(d)
        self.assertEqual(old["id"],new["id"])
        self.assertEqual(len(self.store.list(self.a)),1)
        self.assertEqual(self.store.retrieve(self.a,"skip")[0]["sha256"],fingerprint(d))
    def test_expiry_and_staleness(self):
        d=self.doc(age=STALE+60)
        key=self.save(d)["id"]
        self.assertTrue(self.store.read(self.a,key)["stale"])
        self.assertTrue(self.store.retrieve(self.a,"Python")[0]["stale"])
        with patch("document_memory.time.time",return_value=time.time()+TTL):
            self.assertEqual(self.store.retrieve(self.a,"Python"),[])
            self.assertTrue(self.store.read(self.a,key)["expired"])
        with self.assertRaises(ValueError):self.save(self.doc(age=TTL+60))
    def test_relevant_snippet(self):
        d=self.doc("general information "*70+" critical unittest discovery "+ "more text "*50)
        self.save(d)
        hit=self.store.retrieve(self.a,"critical unittest")[0]
        self.assertIn("critical",hit["excerpt"])
        self.assertLessEqual(len(hit["excerpt"]),900)
        self.assertEqual(self.store.retrieve(self.a,"unknownterm"),[])
    def test_delete(self):
        key=self.save()["id"]
        self.store.delete(self.a,key)
        self.assertEqual(self.store.list(self.a),[])
    def test_bounds_and_url(self):
        for d in (self.doc("x"*2601),self.doc(url="https://127.0.0.1/a"),self.doc(url="https://docs.python.org/?secret=x")):
            with self.assertRaises(ValueError):self.save(d)
    def test_opt_in_and_no_network(self):
        self.save()
        agents=Agents()
        r=agents.start(self.projects,"alpha","test",document_store=self.store)
        a=agents.get(r["id"])
        self.assertIsNone(a.document_store)
        r=agents.start(self.projects,"alpha","test",document_store=self.store,use_documents=True)
        a=agents.get(r["id"])
        a.step(lambda _: '{"action":"plan","steps":["Find docs"]}')
        with patch.object(web,"request") as network:
            a.step(lambda _: '{"action":"doc_lookup","query":"Python unittest"}')
            network.assert_not_called()
        self.assertIn("reviewed_local_memory",a.observations[-1]["result"])
    def test_approved_read_keeps_provenance_without_autosave(self):
        a=AgentRun(self.a,"public docs")
        a.step(lambda _: '{"action":"plan","steps":["Read docs"]}')
        with patch.dict(os.environ,{"UGIA_DOC_HOSTS":"docs.python.org","UGIA_FIRECRAWL_PORT":""}),patch.object(web,"request",return_value=("text/plain","Public docs")) as network:
            r=a.step(lambda _: '{"action":"web_read","url":"https://docs.python.org/3/"}')
            network.assert_not_called()
            a.decide(r["approval"]["decision"],True)
        d=a.documents["https://docs.python.org/3/"]
        self.assertEqual(d["reader"],"direct")
        self.assertIsInstance(d["fetched_at"],int)
        self.assertFalse(self.store.path.exists())
        self.store.save(self.a,d,fingerprint(d))
        self.assertEqual(len(self.store.list(self.a)),1)
if __name__=="__main__":unittest.main()
