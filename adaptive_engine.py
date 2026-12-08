"""Conservative within-team empirical admission, not a hardware speed guarantee."""
from collections import deque
import os
import platform
from statistics import median

class AdaptiveAdmission:
    def __init__(self):
        self.samples={1:deque(maxlen=4),2:deque(maxlen=4)}
        self.reason="initial"
    def choose(self,cap,ready):
        if cap<2 or ready<2:
            self.reason="resource_or_ready_limit";return 1
        a,b=self.samples[1],self.samples[2]
        if len(b)<2:self.reason="parallel_calibration";return 2
        if len(a)<2:self.reason="serial_calibration";return 1
        p1,p2=median(x[0] for x in a),median(x[0] for x in b)
        g1,g2=median(x[1] for x in a),median(x[1] for x in b)
        if max(p1,p2)>1.5*max(1,min(p1,p2)) or max(g1,g2)>1.5*max(1,min(g1,g2)):
            self.reason="incomparable_workloads";return 1
        r1,r2=median(x[2] for x in a),median(x[2] for x in b)
        if r2>=1.15*r1:self.reason="measured_parallel_gain";return 2
        self.reason="serial_or_no_clear_gain";return 1
    def observe(self,n,calls,prompt,completion,seconds):
        if n in (1,2) and calls>=2 and prompt>0 and completion>0 and seconds>0:
            self.samples[n].append((prompt/calls,completion/calls,calls/seconds))
    def status(self):
        return {"reason":self.reason,"samples":{str(n):len(v) for n,v in self.samples.items()},
                "note":"Small comparable-round heuristic, not controlled benchmark or quality score."}

def hardware_report(free_bytes,slots):
    return {"logical_cpus":os.cpu_count(),"architecture":platform.machine(),
            "available_ram_bytes":free_bytes,"configured_slots":slots,
            "recommendations":{"parallel":"compare 1 and 2 slots" if slots>=2 else "single slot",
                               "threads":"benchmark physical-core count if known; no assumed topology",
                               "context":"use smallest context that fits the task; compare 8K/16K/32K"},
            "note":"Local measurements only; no estimated tokens/s, GPU bandwidth or auto model download."}
