"""Operator-reviewed combination of text changes in a new detached worktree.
No merge, commit, push, deletion, or modification of the original project.
"""
import difflib
import hashlib
import json
from pathlib import Path

from edits import snapshot, Plans
from agent_runtime import safe_file
import worktree_engine as w
from writing_team import changed_paths
import build_engine as b

MAX_CHANGES=40
MAX_PREVIEW=512*1024

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=True,
                                     separators=(",",":")).encode("utf-8")).hexdigest()

def validate_source(project,base=None):
    root=w.validate_repo(project)
    current=w.head(root)
    if w.status(root) or (base is not None and current!=base):
        raise ValueError("Original source is dirty or HEAD advanced; review again.")
    return root,current

def read_text(root,rel):
    path=safe_file(root,rel)
    if path.exists() and not path.is_file():raise ValueError("Not a regular text file: "+rel)
    digest,text=snapshot(path)
    if "\x00" in text:raise ValueError("Binary file not supported: "+rel)
    return digest,text

def preview(project,area,assignments):
    root,base=validate_source(project)
    area=w.workspace(root,area)
    if not isinstance(assignments,list) or not 1<=len(assignments)<=5:
        raise ValueError("Select one to five managed worktrees.")
    rows=[]; seen=[]; ids=set(); total=0
    for item in assignments:
        if not isinstance(item,dict) or set(item)!={"id","paths"}:
            raise ValueError("Specify a managed worktree ID and exact authorized paths.")
        ident=item["id"]; paths=item["paths"]
        if not isinstance(ident,str) or ident in ids:raise ValueError("Duplicate or invalid worktree ID.")
        ids.add(ident)
        if not isinstance(paths,list) or not 1<=len(paths)<=8:
            raise ValueError("Specify one to eight exact paths per worktree.")
        authorized=set()
        for rel in paths:
            safe_file(root,rel)
            key=rel.casefold()
            if any(key==old or key.startswith(old+"/") or old.startswith(key+"/") for old in seen):
                raise ValueError("Overlapping file assignment: "+rel)
            seen.append(key);authorized.add(rel)
        _,_,checkout,record=w.locate(root,area,ident)
        if record["base"]!=base:raise ValueError("Worktrees must share the original current base.")
        actual=changed_paths(checkout)
        if len(actual)!=len(set(actual)) or set(actual)-authorized:
            raise ValueError("Unexpected or conflicting worktree paths; resolve first.")
        for rel in sorted(actual):
            before,old=read_text(root,rel)
            after,new=read_text(checkout,rel)
            if after is None:raise ValueError("Deletion not supported: "+rel)
            if before==after:raise ValueError("Non-content or mode-only change not supported: "+rel)
            # Refuse staged changes, ignored entries, type changes and deletions.
            raw=w.git(checkout,"status","--porcelain=v1","-z","--untracked-files=all",
                      "--ignored=matching","--no-renames","--",rel)[0]
            if raw not in (" M "+rel+"\0","?? "+rel+"\0"):
                raise ValueError("Unsupported Git status for "+rel)
            if before is not None:
                # Reject permission changes, including combined text + mode modifications.
                summary=w.git(checkout,"diff","--no-ext-diff","--no-textconv","--summary","HEAD","--",rel)[0]
                if summary.strip():raise ValueError("Metadata changes not supported: "+rel)
            diff="".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                         fromfile="base/"+rel,tofile="candidate/"+rel))
            row={"worktree_id":ident,"path":rel,"before_sha256":before,"after_sha256":after,
                 "operation":"create" if before is None else "modify","diff":diff,"content":new}
            total+=len(json.dumps(row,ensure_ascii=True).encode("utf-8"))
            if len(rows)>=MAX_CHANGES or total>MAX_PREVIEW:raise ValueError("Integration preview exceeds bounds.")
            rows.append(row)
        if changed_paths(checkout)!=actual:raise ValueError("Worktree changed during review.")
    if not rows:raise ValueError("No supported changes to combine.")
    validate_source(root,base)
    payload={"schema":1,"project":str(root),"area":str(area),"base":base,
             "assignments":assignments,"changes":rows}
    return {**payload,"review_sha256":fingerprint(payload),
            "note":"Review full content including untracked files. No semantic correctness or test claim."}

def stage(project,area,assignments,review_sha256,approved=False):
    if approved is not True:raise ValueError("Explicit integration approval required.")
    review=preview(project,area,assignments)
    if review_sha256!=review["review_sha256"]:
        raise ValueError("Integration review changed; no candidate created.")
    root,base=validate_source(project,review["base"])
    record=w.create(root,area,True)
    checkout=Path(record["checkout"])
    try:
        if record["base"]!=base:raise ValueError("Source base advanced.")
        # Recheck source worker contents before copying the exact reviewed bytes.
        if preview(root,area,assignments)["review_sha256"]!=review_sha256:
            raise ValueError("Worker changes no longer match approval.")
        plans=Plans()
        for row in review["changes"]:
            rel=row["path"]
            if read_text(checkout,rel)[0]!=row["before_sha256"]:
                raise ValueError("Candidate base mismatch: "+rel)
            plan=plans.propose(checkout,rel,row["content"])
            plans.approve(checkout,plan["token"])
            if read_text(checkout,rel)[0]!=row["after_sha256"]:
                raise ValueError("Candidate content mismatch: "+rel)
        expected={row["path"] for row in review["changes"]}
        if set(changed_paths(checkout))!=expected:raise ValueError("Unexpected candidate changes.")
        validate_source(root,base)
        manifest={"schema":1,"kind":"integration_candidate","base":base,
                  "review_sha256":review_sha256,"changes":[
                      {k:r[k] for k in ("path","before_sha256","after_sha256","worktree_id")}
                      for r in review["changes"]]}
        with (checkout.parent/"integration.json").open("x",encoding="utf-8") as out:
            json.dump(manifest,out,ensure_ascii=True,indent=2)
        return {**record,"review_sha256":review_sha256,"changed_paths":sorted(expected),
                "source_modified":False,"integrated_into_source":False,"validated":False}
    except (ValueError,OSError) as exc:
        raise ValueError(str(exc)+"; partial candidate retained for manual inspection: "+str(checkout)) from exc

def candidate(project,area,ident):
    root,folder,checkout,record=w.locate(project,area,ident)
    meta=folder/"integration.json"
    if w.linked(meta) or not meta.is_file() or meta.stat().st_size>32768:
        raise ValueError("No completed integration candidate manifest.")
    m=json.loads(meta.read_text(encoding="utf-8"))
    if m.get("schema")!=1 or m.get("kind")!="integration_candidate" or m.get("base")!=record["base"]:
        raise ValueError("Candidate metadata mismatch.")
    validate_source(root,record["base"])
    rows=m.get("changes")
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_CHANGES:
        raise ValueError("Invalid candidate manifest.")
    paths=set()
    for row in rows:
        rel=row["path"]
        if rel in paths or read_text(checkout,rel)[0]!=row["after_sha256"]:
            raise ValueError("Candidate differs from reviewed content.")
        paths.add(rel)
    if set(changed_paths(checkout))!=paths:
        raise ValueError("Candidate paths differ from reviewed content.")
    return checkout,m

def prepare_validation(project,area,ident,profile):
    checkout,m=candidate(project,area,ident)
    review=b.prepare(checkout,profile)
    return review,{"candidate":ident,"integration_review_sha256":m["review_sha256"],
                  "build_review":{k:v for k,v in review.items() if k!="token"}}

def execute_validation(project,area,ident,review,approved=False):
    if approved is not True:raise ValueError("Explicit build/test approval required.")
    checkout,m=candidate(project,area,ident)
    result=b.execute(checkout,review)
    candidate(project,area,ident)
    return {"candidate":ident,"integration_review_sha256":m["review_sha256"],
            "result":result,"integrated_into_source":False,
            "note":"One fixed isolated build/test result only; inspect logs and coverage."}
