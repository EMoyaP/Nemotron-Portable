"""Start Studio first. Explicit task/file assignments and per-edit approval."""
import argparse
import json
from pathlib import Path
from agent_cli import call

def request(action,body):
    return call(action,body,"writing-team")
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project",required=True)
    parser.add_argument("--objective")
    parser.add_argument("--tasks",type=Path,help="Reviewed JSON task array with role, objective, paths")
    parser.add_argument("--persist",action="store_true",help="Consent to unencrypted local checkpoint metadata and history.")
    actions=parser.add_mutually_exclusive_group()
    actions.add_argument("--list-checkpoints",action="store_true")
    actions.add_argument("--resume")
    actions.add_argument("--delete-checkpoint")
    parser.add_argument("--approve-recovery",action="store_true")
    parser.add_argument("--approve-deletion",action="store_true")
    parser.add_argument("--steps",type=int,choices=range(2,49),default=12)
    parser.add_argument("--sequential",action="store_true")
    parser.add_argument("--approve-worktrees",action="store_true")
    args=parser.parse_args()
    if args.list_checkpoints:
        print(json.dumps(request("checkpoints",{"project":args.project}),ensure_ascii=True,indent=2))
        return
    if args.delete_checkpoint:
        if not args.approve_deletion:parser.error("Explicit deletion consent required.")
        print(request("delete-checkpoint",{"project":args.project,"id":args.delete_checkpoint,"consent":True}))
        return
    if args.resume:
        if not args.approve_recovery:parser.error("Explicit recovery consent required.")
        run=request("resume",{"project":args.project,"id":args.resume,"consent":True})
    else:
        if not args.approve_worktrees or not args.objective or not args.tasks:
            parser.error("Provide objective, reviewed tasks and explicitly authorize creation.")
        if args.tasks.stat().st_size>32768:parser.error("Task file exceeds limit.")
        tasks=json.loads(args.tasks.read_text(encoding="utf-8"))
        run=request("start",{"project":args.project,"objective":args.objective,"tasks":tasks,
                             "mode":"sequential" if args.sequential else "auto","limit":args.steps,
                             "consent":True,"persist":args.persist})
    ident=run["id"]
    print("Writing team:",ident,flush=True)
    try:
        while run["state"]=="running":
            pending=next((x for x in run["workers"] if x["state"]=="approval"),None)
            if pending:
                review=pending["approval"]
                print(json.dumps({"role":pending["role"],"worktree":pending["worktree_id"],
                                  "review":{k:v for k,v in review.items() if k!="decision"}},ensure_ascii=True,indent=2))
                allow=input("Approve this specific isolated edit? Type YES: ").strip()=="YES"
                run=request("decide",{"id":ident,"worker":pending["id"],"decision":review["decision"],"allow":allow})
            else:
                run=request("round",{"id":ident})
                print(run["state"],run["rounds"],run["metrics"],flush=True)
        print(json.dumps(run,ensure_ascii=True,indent=2))
        print(json.dumps(request("review",{"id":ident}),ensure_ascii=True,indent=2))
    except (KeyboardInterrupt,EOFError):
        try:request("cancel",{"id":ident})
        finally:print("Worktrees retained; inspect them with worktree_cli. No merge.")
    except Exception:
        print("Team and worktrees retained. Inspect or cancel via writing-team API; no merge.")
        raise
if __name__=="__main__":
    main()
