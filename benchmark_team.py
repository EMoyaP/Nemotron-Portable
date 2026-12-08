"""Opt-in local read-only team comparison. No external APIs, no automatic scoring."""
import argparse
import json
from pathlib import Path
import time
from agent_cli import call

def benchmark(project,objective,count,mode):
    begin=time.monotonic()
    run=call("start",{"project":project,"objective":objective,"count":count,"mode":mode},"team")
    try:
        while run["state"] in ("planning","running","synthesis"):
            run=call("round",{"id":run["id"]},"team")
        return {"mode":mode,"wall_seconds":round(time.monotonic()-begin,3),
                "state":run["state"],"metrics":run["metrics"],"summary":run["summary"],
                "specialists":[{"role":w["role"],"state":w["state"],"steps":w["steps"]} for w in run["workers"]]}
    except (KeyboardInterrupt,EOFError):
        try:call("cancel",{"id":run["id"]},"team")
        finally:raise

def main():
    p=argparse.ArgumentParser(description="Compare sequential and adaptive teams on an authorized local project.")
    p.add_argument("--project",required=True)
    p.add_argument("--objective",required=True)
    p.add_argument("--count",type=int,choices=range(2,6),default=2)
    p.add_argument("--repeat",type=int,choices=range(1,4),default=1)
    p.add_argument("--output",type=Path,required=True,help="Local JSON file; may contain private findings")
    args=p.parse_args()
    if args.output.exists():p.error("Output already exists; choose a new file.")
    results=[]
    for i in range(args.repeat):
        modes=("sequential","auto") if i%2==0 else ("auto","sequential")
        for mode in modes:
            result=benchmark(args.project,args.objective,args.count,mode)
            results.append(result)
            print(mode,result["state"],result["wall_seconds"],flush=True)
    with args.output.open("x",encoding="utf-8") as f:
        json.dump({"project":args.project,"results":results,
                   "note":"Different agent plans may occur. Manual evidence/quality review required. No parity or speedup guarantee."},f,ensure_ascii=False,indent=2)
if __name__=="__main__":main()
