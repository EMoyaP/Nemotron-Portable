"""Local operator CLI for worktree foundation; not a model-accessible tool."""
import argparse
import json
import worktree_engine as w

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("create","inspect","remove-clean"))
    parser.add_argument("--project",required=True)
    parser.add_argument("--workspace",required=True)
    parser.add_argument("--id")
    parser.add_argument("--approve",action="store_true")
    args=parser.parse_args()
    if args.action=="create":
        if args.id:parser.error("ID is generated during creation.")
        result=w.create(args.project,args.workspace,args.approve)
    elif not args.id:parser.error("--id required.")
    elif args.action=="inspect":result=w.inspect(args.project,args.workspace,args.id)
    else:result=w.remove_clean(args.project,args.workspace,args.id,args.approve)
    print(json.dumps(result,ensure_ascii=True,indent=2))

if __name__=="__main__":
    main()
