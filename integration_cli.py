"""Review and stage a candidate outside the source; optionally run reviewed offline validation."""
import argparse
import json
from pathlib import Path
import integration_engine as i

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("preview","stage","validate"))
    parser.add_argument("--project",required=True)
    parser.add_argument("--workspace",required=True)
    parser.add_argument("--assignments",type=Path)
    parser.add_argument("--review-sha256")
    parser.add_argument("--id")
    parser.add_argument("--profile")
    parser.add_argument("--approve-stage",action="store_true")
    args=parser.parse_args()
    if args.action in ("preview","stage"):
        if not args.assignments or args.assignments.stat().st_size>32768:
            parser.error("Provide reviewed JSON assignments (max 32 KiB).")
        assignments=json.loads(args.assignments.read_text(encoding="utf-8"))
        if args.action=="preview":
            result=i.preview(args.project,args.workspace,assignments)
        else:
            if not args.approve_stage or not args.review_sha256:
                parser.error("Stage requires explicit approval and the displayed review SHA-256.")
            result=i.stage(args.project,args.workspace,assignments,args.review_sha256,True)
    else:
        if not args.id or not args.profile:parser.error("Provide candidate ID and fixed profile.")
        review,public=i.prepare_validation(args.project,args.workspace,args.id,args.profile)
        print(json.dumps(public,ensure_ascii=True,indent=2))
        if input("Approve this specific offline validation? Type YES: ").strip()!="YES":
            print("Validation not executed.")
            return 1
        result=i.execute_validation(args.project,args.workspace,args.id,review,True)
    print(json.dumps(result,ensure_ascii=True,indent=2))
    if args.action=="validate":
        r=result["result"]
        return int(r["exit_code"]!=0 or r["timed_out"] or r["truncated"])
    return 0
if __name__=="__main__":
    raise SystemExit(main())
