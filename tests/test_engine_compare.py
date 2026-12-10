import ast
import json
import unittest
from engine_compare import LocalClient, advertised, cases, metric, png_image, summarize, valid_edit, valid_tool

class Client:
    def call(self,path,payload=None):
        return {"data":[{"id":"local"}]}

class EngineCompareTests(unittest.TestCase):
    def test_fixed_endpoint_and_alias(self):
        for engine,port in (("llama.cpp",8080),("polystrata",8086),("extensa",8087)):
            self.assertEqual(LocalClient(engine,"test").base,f"http://127.0.0.1:{port}")
        with self.assertRaises(ValueError):LocalClient("https://example.com","test")
        with self.assertRaises(ValueError):advertised(Client(),"different")
        self.assertEqual(advertised(Client(),"local"),"local")
    def test_metrics_missing_not_invented(self):
        self.assertIsNone(metric({},2)["native_decode_tokens_per_second"])
        self.assertEqual(metric({"usage":{"completion_tokens":80}},2)["wall_tokens_per_second"],40)
    def test_edit_parsed_not_executed(self):
        self.assertTrue(valid_edit(json.dumps({"action":"edit","path":"parser.py","content":"def parse_records(lines): pass\ndef summarize(records): pass"})))
        self.assertFalse(valid_edit(json.dumps({"action":"edit","path":"other.py","content":"pass"})))
    def test_tool_fixture(self):
        obj={"choices":[{"message":{"tool_calls":[{"function":{"name":"ugia_fixture","arguments":'{"value":"UGIA_ARG"}'}}]}}]}
        self.assertTrue(valid_tool(obj))
    def test_vision_payload(self):
        self.assertTrue(png_image().startswith("data:image/png;base64,"))
        self.assertEqual(len(cases("polystrata",True)),6)
        self.assertEqual(len(cases("extensa",False)),5)
    def test_incomplete_report_not_passed(self):
        self.assertFalse(summarize([],2,True)["passed"])
        self.assertIsNone(summarize([],2,True)["code_median_wall_tps"])

if __name__=="__main__":unittest.main()
