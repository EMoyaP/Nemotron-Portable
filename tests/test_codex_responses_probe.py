import io
import json
import unittest
from unittest.mock import patch
import codex_responses_probe as p

def response(text=None,call=None):
    output=[call] if call else [{"type":"message","content":[{"type":"output_text","text":text}]}]
    return {"status":"completed","output":output,"usage":{"input_tokens":12,"output_tokens":5,"total_tokens":17}}

class Fixture:
    def __init__(self,fail=None):
        self.fail=fail;self.paths=[];self.erases=0;self.call={"type":"function_call","name":p.TOOL,"call_id":"fixed","arguments":json.dumps({"value":p.ARG})}
    def request(self,path,body=None,stream=False):
        self.paths.append(path)
        if path=="/v1/models":return {"data":[{"id":"qwen4-local"}]}
        if path=="/slots":return [{"id":0,"is_processing":self.fail=="busy"}]
        if path.endswith("?action=erase"):
            self.erases+=1
            if self.fail=="cleanup" and self.erases>1:raise OSError()
            return {}
        if path.endswith("input_tokens"):return {"input_tokens":12}
        if isinstance(body["input"][-1],dict) and body["input"][-1].get("type")=="function_call_output":
            assert body["input"][-1]["call_id"]=="fixed" and body["input"][-1]["output"]==p.RESULT
            return response(text=p.RESULT)
        if body.get("tools"):
            call=dict(self.call)
            if self.fail=="tool":call["arguments"]='{"value":"unexpected"}'
            return {"response":response(call=call),"events":[{"type":"response.output_item.added","item":{"type":"function_call"}},
                    {"type":"response.function_call_arguments.delta","delta":call["arguments"]}]}
        if stream:return {"response":response(text=p.TEXT),"events":[{"type":"response.output_text.delta","delta":p.TEXT if self.fail!="stream" else "wrong"}]}
        return response(text=p.TEXT)

class ProbeTests(unittest.TestCase):
    def test_passed_fixture(self):
        client=Fixture();r=p.run(client,"qwen4-local")
        self.assertEqual(r["status"],"passed_fixture")
        self.assertEqual(len(r["checks"]),5);self.assertEqual(client.erases,2)
        self.assertFalse(r["codex_harness_validated"]);self.assertFalse(r["commands_executed"])
    def test_bad_tool_blocks_replay(self):
        r=p.run(Fixture("tool"),"qwen4-local")
        self.assertEqual(r["status"],"failed")
        self.assertEqual(r["checks"][-1]["status"],"blocked")
    def test_bad_stream(self):
        self.assertEqual(p.run(Fixture("stream"),"qwen4-local")["status"],"failed")
    def test_busy_refused(self):
        client=Fixture("busy");r=p.run(client,"qwen4-local")
        self.assertEqual(r["status"],"blocked");self.assertEqual(client.erases,0)
    def test_cleanup_gate(self):
        r=p.run(Fixture("cleanup"),"qwen4-local")
        self.assertEqual(r["status"],"failed");self.assertFalse(r["cleanup_confirmed"])
    def test_wrong_model(self):
        self.assertEqual(p.run(Fixture(),"other")["status"],"blocked")
    def test_sse_complete(self):
        raw=('event: response.completed\r\ndata: '+json.dumps({"type":"response.completed","response":response(text=p.TEXT)})+'\r\n\r\ndata: [DONE]\n\n').encode()
        self.assertEqual(p.parse_sse(io.BytesIO(raw))["response"]["status"],"completed")
    def test_sse_incomplete_and_limit(self):
        with self.assertRaises(ValueError):p.parse_sse(io.BytesIO(b'data: {"type":"response.output_text.delta","delta":"x"}\n\n'))
        with patch.object(p,"MAX_BYTES",10):
            with self.assertRaises(ValueError):p.parse_sse(io.BytesIO(b"data: "+b"x"*30+b"\n\n"))
    def test_invalid_endpoint(self):
        with self.assertRaises(ValueError):p.LocalClient(8080,"key").request("http://example.com")
if __name__=="__main__":unittest.main()
