"""Fixed synthetic inference workloads. No user/project data or automatic settings changes."""
import json
import math
import os
import platform
from statistics import median
import time

SUITE="ugia-calibration-v1"
CASES=("copy","retrieve","format")

def workload(name):
    if name=="copy":
        values=["item-%02d"%i for i in range(1,25)]
        task="Copy this array exactly into the answer field: "+json.dumps(values)
        expected=values
    elif name=="retrieve":
        rows=[{"id":"record-%03d"%i,"status":"ready" if i%7==0 else "waiting","value":(i*13)%97} for i in range(1,85)]
        task="From the following records, return only the IDs with status ready, in input order, in the answer array. Records: "+json.dumps(rows,separators=(",",":"))
        expected=[r["id"] for r in rows if r["status"]=="ready"]
    elif name=="format":
        values=[{"name":"module_%02d"%i,"status":"ok" if i%2 else "pending"} for i in range(1,17)]
        task="Copy these objects into the answer array without changing any values or order: "+json.dumps(values)
        expected=values
    else:raise ValueError("Unknown synthetic benchmark case.")
    return [{"role":"system","content":"Return only a JSON object with exactly one field, answer. Follow the task exactly."},
            {"role":"user","content":task}],{"answer":expected}

def evaluate(result,expected):
    try:
        choice=result["choices"][0]
        if choice.get("finish_reason")!="stop":return False
        return json.loads(choice["message"]["content"])==expected
    except (ValueError,TypeError,KeyError,IndexError):
        return False

def finite(value):
    if type(value) not in (int,float) or not math.isfinite(value) or value<0:return None
    return round(value,4)

def profile():
    raw=os.environ.get("UGIA_CALIBRATION_PROFILE","")
    if len(raw)>10000:raise ValueError("Invalid launch profile.")
    if not raw:return None
    obj=json.loads(raw)
    if not isinstance(obj,dict):raise ValueError("Invalid launch profile.")
    # Only non-secret launcher fields, never paths or credentials.
    return {k:obj.get(k) for k in ("runtime_tag","runtime","model_hashes","context","slots","moe","gpu_layers",
        "expert_cache_mib","expert_cpu_share","expert_load_mode","kv_type","threads","batch_threads","batch_size","microbatch","ngram","speculative_mode","draft_tokens","text_only","cpu","gpu")}

def idle_slots(slots):
    """Fail closed for interactive smoke test; not an external-client lease."""
    if not isinstance(slots,list) or not 1<=len(slots)<=2:
        raise ValueError("Expected one or two local inference slots.")
    ids=set()
    for slot in slots:
        if not isinstance(slot,dict) or type(slot.get("id")) is not int or slot["id"] not in (0,1) or slot["id"] in ids:
            raise ValueError("Unexpected local inference slot identity.")
        if slot.get("is_processing") is not False:
            raise ValueError("Local runtime is busy or does not report idle state.")
        ids.add(slot["id"])
    if 0 not in ids:raise ValueError("Benchmark slot unavailable.")
    return next(s.get("n_ctx") for s in slots if s["id"]==0)

def run_case(name,api,port,budget,action_erase,model=None,require_idle=False):
    messages,expected=workload(name)
    models=api("/v1/models",port=port).get("data",[])
    slots=api("/slots",port=port)
    if not models or not isinstance(slots,list):raise ValueError("Local model not ready.")
    from model_policy import advertised_ids, require_model
    ids=advertised_ids(models)
    if model is None:
        if len(ids)!=1:raise ValueError("Explicit benchmark model required.")
        model=ids[0]
    model=require_model(models,model)
    ctx=idle_slots(slots) if require_idle else next((s.get("n_ctx") for s in slots if isinstance(s,dict) and s.get("id")==0),None)
    max_tokens=budget(messages,ctx,512,api,port)
    if require_idle and idle_slots(api("/slots",port=port))!=ctx:
        raise ValueError("Local slot context changed before inference.")
    if not action_erase():raise ValueError("Cannot clear benchmark slot.")
    try:
        start=time.monotonic()
        result=api("/v1/chat/completions",{"model":model,"messages":messages,
            "id_slot":0,"cache_prompt":False,"stream":False,"temperature":0,
            "seed":42,"max_tokens":max_tokens,"timings_per_token":True,
            "response_format":{"type":"json_object"}},port=port)
        elapsed=time.monotonic()-start
        usage=result.get("usage") or {}
        timings=result.get("timings") or {}
        return {"suite":SUITE,"case":name,"passed":evaluate(result,expected),
            "seconds":finite(elapsed),"prompt_tokens":finite(usage.get("prompt_tokens")),
            "completion_tokens":finite(usage.get("completion_tokens")),
            "prompt_tps":finite(timings.get("prompt_per_second")),
            "decode_tps":finite(timings.get("predicted_per_second")),
            "slot_context":ctx,"profile":profile(),"model":model,
            "logical_cpus":os.cpu_count(),"architecture":platform.machine()}
    finally:
        if not action_erase():raise ValueError("Benchmark slot cleanup failed; restart Studio before comparing.")

def summarize(records):
    if not isinstance(records,list) or len(records)>30 or not records:raise ValueError("Invalid benchmark records.")
    first=records[0]
    identity={k:first.get(k) for k in ("suite","model","profile","slot_context","logical_cpus","architecture")}
    if identity["suite"]!=SUITE:raise ValueError("Different benchmark suite.")
    if any(any(r.get(k)!=v for k,v in identity.items()) for r in records):
        raise ValueError("Mixed launch profiles or hardware in report.")
    cases={}
    for name in CASES:
        group=[r for r in records if r.get("case")==name]
        valid=[r for r in group if r.get("passed") is True and finite(r.get("seconds")) is not None and r["seconds"]>0]
        cases[name]={"samples":len(group),"passed":len(valid),
            "median_seconds":median(r["seconds"] for r in valid) if valid else None}
    eligible=(isinstance(identity["profile"],dict) and bool(identity["profile"].get("model_hashes")) and
        all(c["samples"]>=2 and c["samples"]==c["passed"] for c in cases.values()) and
        sum(c["samples"] for c in cases.values())==len(records))
    return {**identity,"cases":cases,"eligible":eligible,
        "score_seconds":round(sum(c["median_seconds"] for c in cases.values()),4) if eligible else None}

def compare(reports):
    if len(reports)<2:raise ValueError("Provide at least two reports.")
    summaries=[summarize(r) for r in reports]
    first=summaries[0]
    for s in summaries:
        if not s["eligible"]:raise ValueError("All cases must pass twice with verified launch metadata.")
        p=s["profile"];ref=first["profile"]
        for k in ("model_hashes","runtime_tag","runtime","cpu","gpu","text_only"):
            if p.get(k)!=ref.get(k):raise ValueError("Different model/runtime/hardware; compare on the same machine.")
        if s["logical_cpus"]!=first["logical_cpus"] or s["architecture"]!=first["architecture"]:
            raise ValueError("Different CPU configuration.")
    order=sorted(range(len(summaries)),key=lambda i:summaries[i]["score_seconds"])
    return {"ranking":[{"report_index":i,"summary":summaries[i]} for i in order],
            "note":"Synthetic single-slot timing only. Best score is not proof of application quality or parallel throughput. No setting applied."}
