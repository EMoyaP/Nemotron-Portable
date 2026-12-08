import unittest
import codex_native_ci as c

class NativeFixtureTests(unittest.TestCase):
    def test_fixed_stream(self):
        events=c.stream_events()
        self.assertEqual([x["sequence_number"] for x in events],list(range(len(events))))
        self.assertEqual(events[-1]["response"]["output"][0]["content"][0]["text"],"UGIA_OK")
        self.assertEqual(events[-1]["type"],"response.completed")
    def test_valid_payload(self):
        c.validate_payload({"model":c.MODEL,"stream":True,"input":[{"role":"user","content":c.PROMPT}]})
    def test_reject_different_model_or_prompt(self):
        for body in ({"model":"other","stream":True,"input":c.PROMPT},
                     {"model":c.MODEL,"stream":False,"input":c.PROMPT},
                     {"model":c.MODEL,"stream":True,"input":"unrelated"}):
            with self.assertRaises(ValueError):c.validate_payload(body)
if __name__=="__main__":unittest.main()
