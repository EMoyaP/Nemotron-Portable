"""Explicit local benchmark and offline comparison of saved reports."""
import argparse
import json
from pathlib import Path
from calibration_engine import CASES, summarize, compare
from agent_cli import call

def main():
    p=argparse.ArgumentParser(description="Run fixed synthetic local tests or compare existing reports.")
    sub=p.add_subparsers(dest="command",required=True)
    run=sub.add_parser("run")
    run.add_argument("--repeat",type=int,choices=(2,3),default=2)
    run.add_argument("--output",type=Path,required=True)
    rank=sub.add_parser("compare")
    rank.add_argument("reports",type=Path,nargs="+")
    a=p.parse_args()
    if a.command=="compare":
        if len(a.reports)>12:p.error("At most twelve reports.")
        reports=[]
        for path in a.reports:
            if path.stat().st_size>1024*1024:p.error("Report exceeds 1 MiB.")
            reports.append(json.loads(path.read_text(encoding="utf-8"))["records"])
        print(json.dumps(compare(reports),ensure_ascii=False,indent=2))
        return
    if a.output.exists():p.error("Output already exists.")
    records=[]
    for i in range(a.repeat):
        cases=CASES if i%2==0 else tuple(reversed(CASES))
        for case in cases:
            row=call("case",{"case":case,"consent":True},"calibration")
            records.append(row)
            print(case,row["passed"],row["seconds"],flush=True)
    report={"records":records,"summary":summarize(records)}
    with a.output.open("x",encoding="utf-8") as stream:json.dump(report,stream,ensure_ascii=False,indent=2)
    print(json.dumps(report["summary"],ensure_ascii=False,indent=2))
if __name__=="__main__":main()
