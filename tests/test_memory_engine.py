import tempfile
import unittest
from pathlib import Path
import uuid
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from memory_engine import MemoryEngine


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.engine = MemoryEngine(self.folder, "model-a", True, budget=1024, min_free=0, min_tokens=2, interval=0)
        self.chat = str(uuid.uuid4())
        self.calls = []
        self.fail_restore = False
        self.fail_save = False

    def tearDown(self):
        self.tmp.cleanup()

    def api(self, path, data, port=None):
        self.calls.append((path, data))
        if path.endswith("action=save"):
            if self.fail_save:
                raise OSError("test")
            (self.folder / data["filename"]).write_bytes(b"cache")
            return {"id_slot":0, "n_saved":12}
        if path.endswith("action=restore"):
            if self.fail_restore:
                raise OSError("test")
            return {"id_slot":0, "n_restored":12}
        if path.endswith("action=erase"):
            return {"id_slot":0,"n_erased":12}
        return {"choices":[{"message":{"content":"ok"}}],"usage":{"prompt_tokens":12,"prompt_tokens_details":{"cached_tokens":3}}}

    def complete(self, engine=None, chat=None, allowed=True):
        return (engine or self.engine).complete(self.api, {"messages":[]}, 8080, chat or self.chat, allowed)

    def test_save_and_reuse(self):
        self.complete()
        self.assertTrue(self.engine.snapshot(self.chat).is_file())
        self.calls.clear()
        self.complete()
        self.assertFalse(any("restore" in p for p,d in self.calls))
        self.assertTrue(self.calls[0][1]["cache_prompt"])

    def test_restore_after_restart(self):
        self.complete()
        self.calls.clear()
        new = MemoryEngine(self.folder,"model-a",True,min_free=0,min_tokens=2)
        self.complete(new)
        self.assertEqual(new.status()["restores"],1)
        self.assertTrue(any("restore" in p for p,d in self.calls))

    def test_version_change_does_not_restore(self):
        self.complete()
        new = MemoryEngine(self.folder,"model-b",True,min_free=0)
        self.calls.clear()
        self.complete(new)
        self.assertFalse(any("restore" in p for p,d in self.calls))

    def test_failed_restore_falls_back(self):
        self.complete()
        new = MemoryEngine(self.folder,"model-a",True,min_free=0)
        self.fail_restore = True
        self.assertEqual(self.complete(new)["choices"][0]["message"]["content"],"ok")
        self.assertEqual(new.status()["failures"],1)

    def test_failed_save_falls_back(self):
        self.fail_save = True
        self.complete()
        self.assertFalse(self.engine.snapshot(self.chat).exists())
        self.assertEqual(self.engine.status()["failures"],1)

    def test_non_chat_never_saves(self):
        self.complete(allowed=False)
        self.assertFalse(any("action=save" in p for p,d in self.calls))
        self.assertFalse(self.engine.snapshot(self.chat).exists())

    def test_delete_all_versions(self):
        self.complete()
        new = MemoryEngine(self.folder,"model-b",True,min_free=0,min_tokens=2)
        self.complete(new)
        new.delete(self.chat,self.api,8080)
        self.assertFalse(self.engine.snapshot(self.chat).exists())
        self.assertFalse(new.snapshot(self.chat).exists())

    def test_budget(self):
        self.engine.budget=4
        self.complete()
        self.assertFalse(self.engine.snapshot(self.chat).exists())
        self.assertEqual(list(self.folder.iterdir()),[])

    def test_disabled_no_slot_calls(self):
        engine=MemoryEngine(self.folder,"model-a",False)
        self.complete(engine)
        self.assertEqual([p for p,d in self.calls],["/v1/chat/completions"])

    def test_agent_cache_run_affinity(self):
        self.engine.complete_agent(self.api,{},8080,"run-a")
        self.calls.clear()
        self.engine.complete_agent(self.api,{},8080,"run-a")
        self.assertEqual(len(self.calls),1)
        self.assertTrue(self.calls[0][1]["cache_prompt"])
        self.engine.complete_agent(self.api,{},8080,"run-b")
        self.assertEqual(self.calls[1][0],"/slots/0?action=erase")
        self.engine.release_agent(self.api,8080,"run-a")
        self.assertEqual(self.engine.agent_owner,("run-b",8080))
        self.engine.release_agent(self.api,8080,"run-b")
        self.assertIsNone(self.engine.agent_owner)
        self.assertEqual(list(self.folder.iterdir()),[])
    def test_agent_to_chat(self):
        self.engine.complete_agent(self.api,{},8080,"run-a")
        self.calls.clear()
        self.complete()
        self.assertEqual(self.calls[0][0],"/slots/0?action=erase")
        self.assertIsNone(self.engine.agent_owner)
        self.assertTrue(self.engine.snapshot(self.chat).exists())
    def test_agent_erase_failure_disables_reuse(self):
        def api(path,data,port=None):
            if "action=erase" in path:raise OSError("test")
            return self.api(path,data,port)
        self.engine.complete_agent(api,{},8080,"run-a")
        self.assertFalse(self.calls[0][1]["cache_prompt"])
        self.assertIsNone(self.engine.agent_owner)
    def test_chat_switch(self):
        self.complete()
        self.complete(chat=str(uuid.uuid4()))
        self.calls.clear()
        self.complete()
        self.assertEqual(self.calls[0][0],"/slots/0?action=erase")
        self.assertEqual(self.calls[1][0],"/slots/0?action=restore")


if __name__=="__main__":
    unittest.main()
