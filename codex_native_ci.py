"""CI-only official Codex executable smoke against a fixed synthetic Responses server.
Never use project files, credentials, actual model inference, or external network.
"""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import time

from codex_appserver_probe import assess, MODEL

RELEASE="rust-v0.169.0"
RELEASE_SOURCE="d32063f96c2dff1dc96af839b3952abb6acfeda4"
ARCHIVE_SHA256="9af4d751fce183faedea629437d5252dbf458eeb04130cf4f97be844621ea985"
KEY="ugia-ci-synthetic-not-a-secret"
PROMPT="Reply with exactly UGIA_OK. Do not use any tool."
MAX_BODY=1024*1024

def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def validate_payload(body):
    if not isinstance(body,dict) or body.get("model")!=MODEL or body.get("stream") is not True:
        raise ValueError("Unexpected model or stream setting.")
    if PROMPT not in json.dumps(body.get("input"),ensure_ascii=True):
        raise ValueError("Missing fixed fixture prompt.")

def stream_events():
    item={"id":"msg_ugia_fixture","type":"message","role":"assistant","status":"completed",
          "content":[{"type":"output_text","text":"UGIA_OK","annotations":[]}]}
    initial_item={**item,"status":"in_progress","content":[]}
    part=item["content"][0]
    response={"id":"resp_ugia_fixture","object":"response","created_at":int(time.time()),
              "model":MODEL,"status":"completed","output":[item],"error":None,
              "incomplete_details":None,"parallel_tool_calls":False,
              "usage":{"input_tokens":100,"output_tokens":4,"total_tokens":104,
                       "input_tokens_details":{"cached_tokens":0},
                       "output_tokens_details":{"reasoning_tokens":0}}}
    events=[
        {"type":"response.created","response":{**response,"status":"in_progress","output":[],"usage":None}},
        {"type":"response.output_item.added","output_index":0,"item":initial_item},
        {"type":"response.content_part.added","item_id":item["id"],"output_index":0,"content_index":0,
         "part":{"type":"output_text","text":"","annotations":[]}},
        {"type":"response.output_text.delta","item_id":item["id"],"output_index":0,"content_index":0,"delta":"UGIA_OK"},
        {"type":"response.output_text.done","item_id":item["id"],"output_index":0,"content_index":0,"text":"UGIA_OK"},
        {"type":"response.content_part.done","item_id":item["id"],"output_index":0,"content_index":0,"part":part},
        {"type":"response.output_item.done","output_index":0,"item":item},
        {"type":"response.completed","response":response}
    ]
    return [{**e,"sequence_number":i} for i,e in enumerate(events)]

class FixtureServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self):
        super().__init__(("127.0.0.1",0),Handler)
        self.lock=threading.Lock()
        self.counts={"models":0,"responses":0,"rejected":0}
    def count(self,key):
        with self.lock:
            self.counts[key]+=1
            return sum(self.counts.values())

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send_json(self,status,body):
        raw=json.dumps(body).encode()
        self.send_response(status);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
    def reject(self):
        self.server.count("rejected")
        self.send_json(400,{"error":{"message":"Unexpected synthetic provider request."}})
    def authorized(self):
        return self.headers.get("Authorization")=="Bearer "+KEY
    def do_GET(self):
        if self.path!="/v1/models" or not self.authorized():return self.reject()
        if self.server.count("models")>12:return self.reject()
        self.send_json(200,{"object":"list","data":[{"id":MODEL,"object":"model","created":0,"owned_by":"synthetic"}]})
    def do_POST(self):
        if self.path!="/v1/responses" or not self.authorized():return self.reject()
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=MAX_BODY:raise ValueError()
            validate_payload(json.loads(self.rfile.read(n)))
        except (ValueError,TypeError):return self.reject()
        if self.server.count("responses")>12:return self.reject()
        raw="".join("event: "+e["type"]+"\ndata: "+json.dumps(e)+"\n\n" for e in stream_events()).encode()
        self.send_response(200);self.send_header("Content-Type","text/event-stream")
        self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)

def run(binary):
    binary=Path(binary).resolve()
    server=FixtureServer()
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix="ugia-native-ci-") as directory:
            port=server.server_address[1]
            report=assess(binary,digest(binary),Path(directory).resolve(),port,8192,KEY,True,True)
        counts=dict(server.counts)
    finally:
        server.shutdown();server.server_close();thread.join(timeout=3)
    # Exact upstream executable and genuine transport, but explicitly synthetic provider.
    passed=(report["status"]=="passed_fixed_turn" and counts["responses"]==1 and counts["rejected"]==0)
    return {"schema":1,"release":RELEASE,"release_source":RELEASE_SOURCE,"archive_sha256":ARCHIVE_SHA256,
            "native_executable":True,"provider_kind":"synthetic_fixture","real_model_inference":False,
            "windows_validated":False,"request_counts":counts,"probe":report,
            "status":"passed_native_fixture" if passed else "failed"}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",type=Path,required=True)
    parser.add_argument("--approve-ci-fixture",action="store_true")
    args=parser.parse_args()
    if not args.approve_ci_fixture:parser.error("Run only the fixed fixture in isolated CI.")
    report=run(args.codex)
    print(json.dumps(report,indent=2))
    return 0 if report["status"]=="passed_native_fixture" else 1
if __name__=="__main__":raise SystemExit(main())
