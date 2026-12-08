"""Fixed native llama.cpp Responses API contract probes. No tool execution."""
import json
import time
import urllib.request
import urllib.error

UPSTREAM="59b716523f1ba73be12a9f0f51eb4c072b7fa523"
MAX_BYTES=512*1024
MAX_LINE=64*1024
TIMEOUT=90
TEXT="UGIA_OK"
TOOL="ugia_fixture"
ARG="UGIA_ARG"
RESULT="UGIA_RESULT"
TOOL_DEF={"type":"function","name":TOOL,"description":"Return the fixed fixture result.",
          "parameters":{"type":"object","properties":{"value":{"type":"string","enum":[ARG]}},
                        "required":["value"],"additionalProperties":False},"strict":True}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class LocalClient:
    def __init__(self,port,key):
        if type(port) is not int or not 1<=port<=65535 or not isinstance(key,str) or not key:
            raise ValueError("Authenticated local runtime required.")
        self.base="http://127.0.0.1:"+str(port)
        self.key=key
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def request(self,path,body=None,stream=False):
        if path not in {"/v1/models","/slots","/slots/0?action=erase","/slots/1?action=erase",
                        "/v1/responses","/v1/responses/input_tokens"}:
            raise ValueError("Unsupported fixture endpoint.")
        req=urllib.request.Request(self.base+path,data=None if body is None else json.dumps(body).encode("utf-8"),
                                   headers={"Content-Type":"application/json","Authorization":"Bearer "+self.key})
        start=time.monotonic()
        with self.opener.open(req,timeout=TIMEOUT) as r:
            if stream:
                if r.headers.get_content_type()!="text/event-stream":raise ValueError("Expected SSE content type.")
                return parse_sse(r,start)
            raw=r.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:raise ValueError("Response exceeds probe bound.")
            return json.loads(raw)

def parse_sse(stream,start=None):
    if start is None:start=time.monotonic()
    size=0;events=[];data=[];done=False
    def flush():
        nonlocal done
        if not data:return
        value="\n".join(data);data.clear()
        if value=="[DONE]":done=True;return
        obj=json.loads(value)
        if not isinstance(obj,dict) or not isinstance(obj.get("type"),str):
            raise ValueError("Invalid Responses SSE event.")
        events.append(obj)
        if len(events)>2000:raise ValueError("Too many SSE events.")
    while True:
        if time.monotonic()-start>TIMEOUT:raise TimeoutError("SSE probe time limit.")
        line=stream.readline(MAX_LINE+1)
        if not line:break
        size+=len(line)
        if len(line)>MAX_LINE or size>MAX_BYTES:raise ValueError("SSE response exceeds probe bound.")
        line=line.decode("utf-8").rstrip("\r\n")
        if not line:flush()
        elif line.startswith("data:"):data.append(line[5:].lstrip(" "))
        if done:break
    flush()
    completed=[e.get("response") for e in events if e["type"]=="response.completed"]
    if len(completed)!=1 or any(e["type"] in {"error","response.failed","response.incomplete"} for e in events):
        raise ValueError("Stream did not complete successfully.")
    return {"response":completed[0],"events":events}

def output_items(response):
    if not isinstance(response,dict) or response.get("status")!="completed" or not isinstance(response.get("output"),list):
        raise ValueError("Expected completed Responses object.")
    return response["output"]

def text_output(response,expected):
    items=output_items(response)
    if any(not isinstance(i,dict) for i in items):raise ValueError("Invalid output item.")
    if any(i.get("type")=="function_call" for i in items):raise ValueError("Unexpected function call.")
    parts=[]
    for item in items:
        if item.get("type")=="message":
            for c in item.get("content",[]):
                if c.get("type")=="output_text":parts.append(c.get("text",""))
    if "".join(parts).strip()!=expected:raise ValueError("Unexpected fixture answer.")
    return usage(response)

def usage(response):
    u=response.get("usage")
    if not isinstance(u,dict):return {"usage_reported":False}
    numbers={k:u[k] for k in ("input_tokens","output_tokens","total_tokens") if type(u.get(k)) is int and u[k]>=0}
    return {"usage_reported":len(numbers)==3,**numbers}

def tool_output(response):
    items=output_items(response)
    calls=[i for i in items if isinstance(i,dict) and i.get("type")=="function_call"]
    if len(calls)!=1:raise ValueError("Expected one synthetic function call.")
    c=calls[0]
    if c.get("name")!=TOOL or not isinstance(c.get("call_id"),str) or not c["call_id"] or len(c["call_id"])>256:
        raise ValueError("Unexpected function identity.")
    if not isinstance(c.get("arguments"),str) or json.loads(c["arguments"])!={"value":ARG}:
        raise ValueError("Unexpected tool arguments.")
    return {k:c[k] for k in ("type","name","call_id","arguments")}

def input_message(text):
    return {"role":"user","content":[{"type":"input_text","text":text}]}

def run(client,model):
    report={"schema":1,"llama_cpp_reference":UPSTREAM,"model":model,"checks":[],
            "status":"blocked","native_responses":True,"codex_harness_validated":False,
            "commands_executed":False,"cleanup_confirmed":False}
    slots=[]
    def record(name,fn):
        start=time.monotonic()
        try:
            details=fn()
            report["checks"].append({"name":name,"status":"passed","seconds":round(time.monotonic()-start,3),**(details or {})})
            return True
        except Exception as exc:
            # Do not log request headers, arbitrary model output or remote error body.
            detail=str(exc)[:240] if isinstance(exc,ValueError) and not isinstance(exc,json.JSONDecodeError) else type(exc).__name__
            report["checks"].append({"name":name,"status":"failed","seconds":round(time.monotonic()-start,3),"reason":detail})
            return False
    def clear():
        for slot in slots:client.request("/slots/"+str(slot)+"?action=erase",{})
    try:
        models=client.request("/v1/models").get("data",[])
        if model not in [m.get("id") for m in models if isinstance(m,dict)]:
            raise ValueError("Expected configured local model is not loaded.")
        runtime_slots=client.request("/slots")
        if not isinstance(runtime_slots,list) or not 1<=len(runtime_slots)<=2:raise ValueError("Unexpected runtime slot configuration.")
        for s in runtime_slots:
            if not isinstance(s,dict) or type(s.get("id")) is not int or s["id"] not in (0,1) or s["id"] in slots:
                raise ValueError("Unexpected runtime slot identity.")
            if s.get("is_processing") is not False:raise ValueError("Cannot confirm local inference slot is idle.")
            slots.append(s["id"])
    except Exception as exc:
        report["reason"]=type(exc).__name__ if not isinstance(exc,ValueError) else str(exc)[:240]
        return report
    try:
        clear()
    except Exception:
        report["reason"]="Cannot clear volatile slot state before probe."
        return report
    common={"model":model,"store":False,"max_output_tokens":512}
    prompt=[input_message("Reply with exactly UGIA_OK, without punctuation or explanation.")]
    tool_prompt=[input_message("Call ugia_fixture exactly once with value UGIA_ARG. After receiving its result, reply with that result exactly.")]
    call=None
    def count():
        r=client.request("/v1/responses/input_tokens",{"model":model,"input":prompt})
        if type(r.get("input_tokens")) is not int or r["input_tokens"]<=0:raise ValueError("Invalid input token count.")
        return {"input_tokens":r["input_tokens"]}
    def plain():
        return text_output(client.request("/v1/responses",dict(common,input=prompt,stream=False)),TEXT)
    def stream():
        r=client.request("/v1/responses",dict(common,input=prompt,stream=True),stream=True)
        deltas=[e.get("delta") for e in r["events"] if e["type"]=="response.output_text.delta"]
        if not deltas or any(not isinstance(d,str) for d in deltas) or "".join(deltas).strip()!=TEXT:
            raise ValueError("Invalid streamed text deltas.")
        return {"delta_events":len(deltas),**text_output(r["response"],TEXT)}
    def function():
        nonlocal call
        r=client.request("/v1/responses",dict(common,input=tool_prompt,stream=True,tools=[TOOL_DEF],
                         tool_choice={"type":"function","name":TOOL}),stream=True)
        checked=tool_output(r["response"])
        events=r["events"]
        deltas=[e.get("delta") for e in events if e["type"]=="response.function_call_arguments.delta"]
        if not deltas or any(not isinstance(d,str) for d in deltas) or json.loads("".join(deltas))!={"value":ARG}:
            raise ValueError("Invalid streamed tool argument deltas.")
        if not any(e["type"]=="response.output_item.added" and e.get("item",{}).get("type")=="function_call" for e in events):
            raise ValueError("Missing streamed function call item.")
        call=checked
        return {"synthetic_tool_call":True,"argument_delta_events":len(deltas),**usage(r["response"])}
    def replay():
        # No tool implementation is invoked. Result is a constant, never a command.
        r=client.request("/v1/responses",dict(common,input=tool_prompt+[call,{"type":"function_call_output",
                         "call_id":call["call_id"],"output":RESULT}],tools=[TOOL_DEF],tool_choice="none",stream=False))
        return text_output(r,RESULT)
    try:
        record("input_token_count",count)
        record("nonstream_text",plain)
        record("stream_text",stream)
        if record("stream_function_call",function):record("function_result_replay",replay)
        else:report["checks"].append({"name":"function_result_replay","status":"blocked","reason":"Tool call fixture did not pass."})
    finally:
        try:
            clear()
            report["cleanup_confirmed"]=True
        except Exception:report["cleanup_confirmed"]=False
    report["status"]="passed_fixture" if report["cleanup_confirmed"] and len(report["checks"])==5 and all(c["status"]=="passed" for c in report["checks"]) else "failed"
    return report
