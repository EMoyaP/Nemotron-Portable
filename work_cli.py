"""Operator-driven local work queue. Never polls GitHub or accepts untrusted remote requests."""
import argparse
import json
from pathlib import Path
from agent_cli import call
from work_engine import EVENTS

def main():
    p=argparse.ArgumentParser(description="Review, queue and execute local read-only work items.")
    p.add_argument("--project",required=True)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("list")
    add=sub.add_parser("enqueue")
    add.add_argument("--source",choices=sorted(EVENTS),required=True)
    add.add_argument("--event-id",required=True)
    add.add_argument("--description-file",type=Path,required=True,help="Local reviewed UTF-8 description, max 1200 characters")
    for action in ("run","continue","cancel","interrupt","delete"):
        parser=sub.add_parser(action);parser.add_argument("work_id")
    a=p.parse_args()
    base={"project":a.project}
    if a.command=="list":
        print(json.dumps(call("list",base,"work"),ensure_ascii=False,indent=2));return
    if a.command=="enqueue":
        if a.description_file.stat().st_size>4800:p.error("Description file too large.")
        text=a.description_file.read_text(encoding="utf-8-sig")
        print(text)
        if input("Store this event description locally, unencrypted? Type YES: ").strip()!="YES":return
        result=call("enqueue",{**base,"source":a.source,"event_id":a.event_id,"objective":text,"consent":True},"work")
    else:
        body={**base,"work_id":a.work_id,"consent":True}
        if input("Authorize this local work operation (read-only agent execution for run/continue)? Type YES: ").strip()!="YES":return
        if a.command in ("run","continue"):
            try:
                result=call("start" if a.command=="run" else "round",body,"work")
                while result["item"]["state"]=="running":
                    print(result.get("team",{}).get("state"),flush=True)
                    result=call("round",body,"work")
            except (KeyboardInterrupt,EOFError):
                print("No new rounds submitted. Use cancel or continue explicitly.");return
        else:result=call(a.command,body,"work")
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
