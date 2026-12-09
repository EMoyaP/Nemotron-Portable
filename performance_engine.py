"""Volatile aggregate metrics. No prompt, response or project data stored."""
from collections import deque
import math
import threading

def number(value):
    return float(value) if type(value) in (int,float) and math.isfinite(value) and value>=0 else None

class Performance:
    def __init__(self):
        self.records=deque(maxlen=64)
        self.lock=threading.Lock()
    def record(self,kind,result,elapsed,preflight=0):
        usage=result.get("usage")
        usage=usage if isinstance(usage,dict) else {}
        details=usage.get("prompt_tokens_details")
        details=details if isinstance(details,dict) else {}
        timings=result.get("timings")
        timings=timings if isinstance(timings,dict) else {}
        row={"kind":kind,"seconds":number(elapsed),"preflight_seconds":number(preflight),
             "prompt_tokens":number(usage.get("prompt_tokens")),
             "completion_tokens":number(usage.get("completion_tokens")),
             "cached_tokens":number(details.get("cached_tokens")),
             "prompt_tokens_per_second":number(timings.get("prompt_per_second")),
             "decode_tokens_per_second":number(timings.get("predicted_per_second"))}
        with self.lock:self.records.append(row)
    def status(self):
        with self.lock:rows=list(self.records)
        output={}
        for kind in sorted({r["kind"] for r in rows}):
            items=[r for r in rows if r["kind"]==kind]
            d={"calls":len(items)}
            for key in ("seconds","preflight_seconds","prompt_tokens","completion_tokens","cached_tokens",
                        "prompt_tokens_per_second","decode_tokens_per_second"):
                values=[r[key] for r in items if r[key] is not None]
                d[key+"_samples"]=len(values)
                d[key+"_mean"]=round(sum(values)/len(values),3) if values else None
            output[kind]=d
        return {"window":len(rows),"by_kind":output,"note":"Native timing fields only when reported. Request duration includes local API overhead, not UI TTFT."}


def inference_breakdown(result,elapsed,preflight):
    usage=result.get("usage")
    usage=usage if isinstance(usage,dict) else {}
    timings=result.get("timings")
    timings=timings if isinstance(timings,dict) else {}
    def seconds(key):
        value=number(timings.get(key))
        return round(value/1000,4) if value is not None else None
    total=number(elapsed);before=number(preflight)
    prompt=seconds("prompt_ms");decode=seconds("predicted_ms")
    return {"request_seconds":total,"preflight_seconds":before,
            "native_prompt_seconds":prompt,"native_decode_seconds":decode,
            "other_seconds":round(max(0,total-before-prompt-decode),4) if None not in (total,before,prompt,decode) else None,
            "prompt_tokens":number(usage.get("prompt_tokens")),
            "completion_tokens":number(usage.get("completion_tokens")),
            "prompt_tps":number(timings.get("prompt_per_second")),
            "decode_tps":number(timings.get("predicted_per_second")),
            "note":"Last native request only; not TTFT or total step including retries. Other is residual, not an identified bottleneck."}
