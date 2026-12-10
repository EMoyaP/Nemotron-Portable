"""Operator-run local engine compatibility and latency probe. No tool execution,
model downloads, server launch, project access or automatic provider promotion."""
import argparse
import ast
import base64
import getpass
import json
import math
import os
from pathlib import Path
import statistics
import struct
import time
import urllib.request
import zlib
from agent_protocol import decode, PLAN_FORMAT, response_content

PORTS={"llama.cpp":8080,"polystrata":8086,"extensa":8087}
MAX_RESPONSE=2*1024*1024
TOOLS={"plan":{"steps"},"edit":{"path","content"}}
PLAN_PROMPT="Plan a local HTML, CSS and JavaScript greeting web application. Return only JSON with action=plan and steps, 1-6 concise strings."
CODE_PROMPT=("Return only a JSON object with action=edit, path=parser.py, and content containing complete Python source. "
             "Implement parse_records(lines), returning a list of dictionaries with name and integer score, "
             "ignoring blank lines and rejecting malformed or negative scores. Include a docstring and type hints. "
             "Also implement summarize(records) returning count, minimum, maximum and mean, handling empty input. "
             "Use only Python standard library. Do not execute anything.")
SPEED_PROMPT=("Write a self-contained, readable Python module for an in-memory task scheduler. "
              "Include typed Task and Scheduler classes, dependency validation, cycle detection, topological order, "
              "priority ordering, error handling, and docstrings. Return code only, with at least 60 lines. "
              "No external dependencies, filesystem access or network access.")
TOOL={"type":"function","function":{"name":"ugia_fixture","description":"Return the supplied value. Synthetic tool; not executed.",
      "parameters":{"type":"object","properties":{"value":{"type":"string"}},"required":["value"],"additionalProperties":False}}}

def png_image():
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
    # Large green square on white; no external image, EXIF or user data.
    width=height=160
    pixels=b"".join(b"\0"+b"".join(b"\x00\xaa\x00" if 24<=x<136 and 24<=y<136 else b"\xff\xff\xff"
                        for x in range(width)) for y in range(height))
    png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(pixels))+chunk(b"IEND",b"")
    return "data:image/png;base64,"+base64.b64encode(png).decode("ascii")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class LocalClient:
    def __init__(self,engine,key):
        if engine not in PORTS or not isinstance(key,str) or not key or len(key)>1024:
            raise ValueError("Select a known engine and supply its local API key.")
        self.base="http://127.0.0.1:"+str(PORTS[engine])
        self.key=key
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def call(self,path,payload=None):
        if path not in {"/v1/models","/v1/chat/completions"}:
            raise ValueError("Unsupported probe path.")
        req=urllib.request.Request(self.base+path,data=None if payload is None else json.dumps(payload).encode(),
                headers={"Content-Type":"application/json","Authorization":"Bearer "+self.key})
        with self.opener.open(req,timeout=300) as res:
            raw=res.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:raise ValueError("Response exceeds probe limit.")
        obj=json.loads(raw)
        if not isinstance(obj,dict):raise ValueError("Invalid response object.")
        return obj

def advertised(client,model):
    rows=client.call("/v1/models").get("data")
    if not isinstance(rows,list) or not 1<=len(rows)<=256:
        raise ValueError("Model catalog invalid or empty.")
    ids=[row.get("id") for row in rows if isinstance(row,dict)]
    if model not in ids:raise ValueError("Requested model ID not advertised by this engine.")
    return model

def number(value):
    return value if type(value) in (int,float) and math.isfinite(value) and value>=0 else None

def metric(result,seconds):
    usage=result.get("usage")
    usage=usage if isinstance(usage,dict) else {}
    native=result.get("timings")
    native=native if isinstance(native,dict) else {}
    count=number(usage.get("completion_tokens"))
    return {"seconds":round(seconds,4),"prompt_tokens":number(usage.get("prompt_tokens")),
            "completion_tokens":count,
            "wall_tokens_per_second":round(count/seconds,3) if count is not None and seconds>0 else None,
            "native_decode_tokens_per_second":number(native.get("predicted_per_second")),
            "native_prompt_tokens_per_second":number(native.get("prompt_per_second"))}

def code_shape(text,names):
    text=text.strip()
    if text.startswith("\x60\x60\x60python\n") and text.endswith("\n\x60\x60\x60"):
        text=text[10:-4]
    tree=ast.parse(text)
    found={n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    return set(names)<=found

def cases(engine,vision):
    # Standard JSON Schema wrapper for third-party engines; retain existing
    # native llama.cpp schema format for the reference engine.
    plan_schema=PLAN_FORMAT if engine=="llama.cpp" else {"type":"json_schema","json_schema":{"name":"ugia_plan","strict":True,"schema":PLAN_FORMAT["schema"]}}
    rows=[("text","Reply with exactly UGIA_OK and nothing else.",64,{},lambda result:response_content(result).strip()=="UGIA_OK"),
          ("plan",PLAN_PROMPT,512,{"response_format":plan_schema},
            lambda result:bool(decode(response_content(result),TOOLS,True)["steps"])),
          ("edit",CODE_PROMPT,1024,{"response_format":{"type":"json_object"}},
            lambda result:valid_edit(response_content(result))),
          ("code",SPEED_PROMPT,1536,{},lambda result:code_shape(response_content(result),["Task","Scheduler"])),
          ("tool","Call ugia_fixture exactly once with value UGIA_ARG. Do not answer in prose.",256,
           {"tools":[TOOL],"tool_choice":{"type":"function","function":{"name":"ugia_fixture"}}},valid_tool)]
    if vision:
        rows.append(("vision",[{"type":"text","text":"Which color is the central square? Reply only GREEN, RED or BLUE."},
                               {"type":"image_url","image_url":{"url":png_image()}}],128,{},lambda result:response_content(result).strip().upper()=="GREEN"))
    return rows

def valid_edit(raw):
    obj=decode(raw,TOOLS,False)
    return obj["action"]=="edit" and obj["path"]=="parser.py" and code_shape(obj["content"],["parse_records","summarize"])

def valid_tool(result):
    calls=result["choices"][0]["message"].get("tool_calls")
    if not isinstance(calls,list) or len(calls)!=1:return False
    fn=calls[0]["function"]
    args=fn.get("arguments")
    return fn.get("name")=="ugia_fixture" and isinstance(args,str) and json.loads(args)=={"value":"UGIA_ARG"}

def run(client,engine,model,repeat=2,vision=True):
    if engine not in PORTS or type(repeat) is not int or repeat not in (2,3):
        raise ValueError("Invalid probe settings.")
    advertised(client,model)
    records=[]
    for i in range(repeat):
        fixtures=cases(engine,vision)
        if i%2:fixtures.reverse()
        for case,prompt,cap,extra,check in fixtures:
            body={"model":model,"messages":[{"role":"user","content":prompt}],
                  "temperature":0,"max_tokens":cap,"stream":False,**extra}
            # Engine-specific knobs must be recorded, not silently retried.
            if engine=="llama.cpp":body["chat_template_kwargs"]={"enable_thinking":False}
            else:body["reasoning_effort"]="none"
            start=time.monotonic()
            result={}
            try:
                result=client.call("/v1/chat/completions",body)
                elapsed=time.monotonic()-start
                passed=bool(check(result))
                error=None if passed else "fixture_mismatch"
            except Exception as exc:
                elapsed=time.monotonic()-start
                passed=False
                # Never store raw response, credentials, exception URLs or code.
                error=getattr(exc,"code",None) or type(exc).__name__
                if not isinstance(error,str):error=type(exc).__name__
            row={"case":case,"repeat":i+1,"passed":passed,"error":error,**metric(result,elapsed)}
            records.append(row)
            print(f"{engine} {case} {i+1}/{repeat}: {passed} {row['seconds']}s",flush=True)
            # Do not keep hammering a failing/unresponsive server.
            if error in {"TimeoutError","URLError","ConnectionError","ConnectionResetError"}:
                return records
    return records

def summarize(records,repeat,vision):
    expected={"text","plan","edit","code","tool"}|({"vision"} if vision else set())
    complete=len(records)==repeat*len(expected) and {(r["case"],r["repeat"]) for r in records}=={(c,i+1) for c in expected for i in range(repeat)}
    def med(key):
        values=[r[key] for r in records if r["case"]=="code" and r["passed"] and r[key] is not None]
        return round(statistics.median(values),3) if len(values)==repeat else None
    return {"complete":complete,"passed":complete and all(r["passed"] for r in records),
            "vision_tested":vision,"code_median_wall_tps":med("wall_tokens_per_second"),
            "code_median_native_decode_tps":med("native_decode_tokens_per_second"),
            "code_median_seconds":med("seconds"),
            "note":"Wall tokens/s includes prefill and HTTP. Native rates are backend-reported, not normalized. Code checks parse/shape only; generated code is never executed. No Agent Engine or GPU stability certification."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine",required=True,choices=PORTS)
    p.add_argument("--model",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--repeat",type=int,choices=(2,3),default=2)
    p.add_argument("--text-only",action="store_true")
    p.add_argument("--confirm-idle-supervised",action="store_true")
    args=p.parse_args()
    if not args.confirm_idle_supervised:p.error("Close other model engines and supervise memory/temperature first.")
    if args.output.exists():p.error("Use a new report path.")
    key=os.environ.get("UGIA_COMPARE_API_KEY") or getpass.getpass("Local engine API key: ")
    records=run(LocalClient(args.engine,key),args.engine,args.model,args.repeat,not args.text_only)
    report={"schema":1,"engine":args.engine,"model":args.model,"records":records,
            "summary":summarize(records,args.repeat,not args.text_only)}
    with args.output.open("x",encoding="utf-8") as file:json.dump(report,file,indent=2,allow_nan=False)
    print(json.dumps(report["summary"],indent=2))
    return 0 if report["summary"]["passed"] else 1

if __name__=="__main__":raise SystemExit(main())
