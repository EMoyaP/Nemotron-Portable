"""Run fixed Responses API contract probes against the running local Studio."""
import argparse
import json
from pathlib import Path
from agent_cli import call

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve-fixed-fixtures",action="store_true")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if not args.approve_fixed_fixtures:parser.error("Explicit consent to synthetic local inference required.")
    report=call("responses-probe",{"consent":True},"codex")
    text=json.dumps(report,ensure_ascii=True,indent=2)
    if args.output:
        with args.output.open("x",encoding="utf-8") as out:out.write(text+"\n")
    print(text)
    return 0 if report["status"]=="passed_fixture" else 1
if __name__=="__main__":raise SystemExit(main())
