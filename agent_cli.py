"""CLI for the running local Studio backend. Explicit confirmation for each action."""
import argparse
import json
import urllib.request

def call(path, body=None, namespace='agent'):
    req=urllib.request.Request("http://127.0.0.1:8765/api/"+namespace+"/"+path,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={"Content-Type":"application/json"})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=900) as r:
        return json.load(r)
def main():
    parser=argparse.ArgumentParser(description="UGIA Studio local agent; start Studio first.")
    parser.add_argument("objective",nargs="?")
    parser.add_argument("--project",default=".")
    parser.add_argument("--skill",default="")
    parser.add_argument("--steps",type=int,choices=range(2,49),default=12)
    parser.add_argument("--new-project",help="Explicitly create an empty local project before running")
    parser.add_argument("--detect-build",action="store_true",help="Inspect matching local build profiles without executing anything")
    parser.add_argument("--projects",action="store_true")
    parser.add_argument("--team",type=int,choices=range(2,6))
    parser.add_argument("--sequential",action="store_true")
    parser.add_argument("--strict-skills",action="store_true",help="Only dynamically load previously reviewed skill text; do not combine with --skill")
    parser.add_argument("--documents",action="store_true",help="Retrieve reviewed public document excerpts from this project")
    parser.add_argument("--review-documents",action="store_true",help="Review and optionally save public excerpts fetched in this run")
    parser.add_argument("--experience",action="store_true",help="Retrieve reviewed local project lessons")
    parser.add_argument("--shared-experience",action="store_true",help="Also retrieve explicitly shared lessons; requires --experience")
    parser.add_argument("--checkpoint",action="store_true",help="Save an explicit local checkpoint at end of single-agent run")
    args=parser.parse_args()
    if args.projects:
        print(json.dumps(call("projects"),ensure_ascii=False,indent=2)); return
    if args.new_project:
        args.project=call("create-project",{"name":args.new_project})["project"]
        print("Created project:",args.project)
        if not args.objective:return
    if args.detect_build:
        print(json.dumps(call("detect",{"project":args.project},"build"),ensure_ascii=False,indent=2)); return
    if not args.objective: parser.error("Provide an objective.")
    if args.team and args.strict_skills:parser.error("--strict-skills currently applies to single-agent mode only.")
    if args.team:
        run=call("start",{"project":args.project,"objective":args.objective,"skill":args.skill,"count":args.team,"mode":"sequential" if args.sequential else "auto"},"team")
        try:
            while run["state"] in ("planning","running","synthesis"):
                run=call("round",{"id":run["id"]},"team")
                print(run["state"],run["rounds"],run["metrics"])
            print(json.dumps(run,ensure_ascii=False,indent=2))
        except (KeyboardInterrupt,EOFError):
            try:call("cancel",{"id":run["id"]},"team")
            except Exception:print("No cancellation confirmation; no more rounds submitted.")
        return
    run=call("start",{"project":args.project,"objective":args.objective,"skill":args.skill,"limit":args.steps,"use_experiences":args.experience,"shared_experiences":args.shared_experience,"use_documents":args.documents,"strict_skills":args.strict_skills})
    printed=0
    try:
        while run["state"] in ("ready","approval"):
            if run["state"]=="ready":
                run=call("step",{"id":run["id"]})
            else:
                review=run["approval"]
                print(json.dumps({k:v for k,v in review.items() if k!="decision"},ensure_ascii=False,indent=2))
                allow=input("Approve this specific operation? Type YES: ").strip()=="YES"
                run=call("decide",{"id":run["id"],"decision":review["decision"],"allow":allow})
            for e in run["events"][printed:]: print(e["step"],e["action"],e["detail"])
            printed=len(run["events"])
        print(run["state"],run["summary"])
        if args.review_documents:
            for doc in call("run",{"id":run["id"]},"documents"):
                print(json.dumps(doc,ensure_ascii=False,indent=2))
                if input("Save this reviewed public excerpt locally (unencrypted)? Type YES: ").strip()=="YES":
                    print(call("save",{"id":run["id"],"url":doc["url"],"sha256":doc["sha256"],"consent":True},"documents"))
        if args.checkpoint:
            print("Local checkpoint:",call("save",{"id":run["id"],"consent":True},"checkpoint"))
    except (KeyboardInterrupt,EOFError):
        print("\nStopping after the current operation; approved changes are not reverted.")
        try: call("cancel",{"id":run["id"]})
        except Exception: print("Unable to confirm cancellation; no new steps will be submitted.")
if __name__=="__main__": main()
