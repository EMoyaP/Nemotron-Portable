"""Operator-only foundation for isolated Git checkouts; no automatic merges or model shell."""
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import tempfile

from edits import linked
from execution_engine import run_bounded

IDENT=re.compile(r"^[0-9a-f]{24}$")
OID=re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")

def directory(path):
    p=Path(os.path.abspath(path))
    if not p.is_dir() or any(linked(q) for q in (p,*p.parents)):
        raise ValueError("Use an existing directory without symlink/reparse ancestors.")
    return p.resolve()

def git(root,*args,allow=(0,)):
    exe=shutil.which("git.exe" if os.name=="nt" else "git")
    if not exe:raise ValueError("Trusted local Git is required; no automatic installation.")
    env={k:v for k,v in os.environ.items() if k.upper() in {
        "PATH","SYSTEMROOT","WINDIR","TEMP","TMP","HOME","USERPROFILE","APPDATA",
        "LOCALAPPDATA","LANG","LC_ALL","PATHEXT","SYSTEMDRIVE","PROGRAMFILES","PROGRAMFILES(X86)"}}
    env.update({"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":os.devnull,
                "GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0",
                "GIT_NO_REPLACE_OBJECTS":"1","GIT_NO_LAZY_FETCH":"1",
                "GIT_PROTOCOL_FROM_USER":"0","LC_ALL":"C"})
    with tempfile.TemporaryDirectory(prefix="ugia-no-hooks-") as hooks:
        cmd=[str(Path(exe).resolve()),"-C",str(root),"-c","core.hooksPath="+hooks,
             "-c","core.fsmonitor=false","-c","protocol.allow=never",
             "-c","submodule.recurse=false",*args]
        result=run_bounded(cmd,60,env)
    if result["timed_out"] or result["truncated"] or result["exit_code"] not in allow:
        raise ValueError("Bounded Git command failed or output exceeded limit: "+result["output"][:3000])
    return result["output"],result["exit_code"]

def head(root):
    value=git(root,"rev-parse","--verify","HEAD")[0].strip()
    if not OID.fullmatch(value):raise ValueError("Invalid Git HEAD.")
    return value

def common(root):
    return Path(git(root,"rev-parse","--path-format=absolute","--git-common-dir")[0].strip()).resolve()

def validate_repo(root):
    root=directory(root)
    if Path(git(root,"rev-parse","--show-toplevel")[0].strip()).resolve()!=root:
        raise ValueError("Select the exact repository root.")
    if not (root/".git").is_dir() or linked(root/".git"):
        raise ValueError("Use an ordinary trusted main Git checkout, not a linked worktree.")
    if common(root)!=(root/".git").resolve():
        raise ValueError("Unexpected shared Git directory.")
    # Refuse local settings that may execute filters or import other configuration.
    # This is not a sandbox: the operator must trust Git and the entire repository.
    keys,code=git(root,"config","--local","--no-includes","--name-only","--get-regexp",
                  r"^(filter[.]|include[.]|includeif[.]|extensions[.]partialclone|remote[.].*[.]promisor|core[.]worktree|core[.]sshcommand)",allow=(0,1))
    if code==0 and keys.strip():raise ValueError("Unsupported local Git configuration; review repository first.")
    return root

def status(root,ignored=False):
    args=["status","--porcelain=v1","--untracked-files=all","--ignore-submodules=none"]
    if ignored:args.append("--ignored=matching")
    return git(root,*args)[0]

def workspace(root,path):
    area=directory(path)
    if area==root or area.is_relative_to(root) or root.is_relative_to(area):
        raise ValueError("Choose a separate dedicated worktree directory outside the project.")
    return area

def create(project,area,approved=False):
    if approved is not True:raise ValueError("Explicit operator approval required.")
    root=validate_repo(project)
    area=workspace(root,area)
    if status(root):raise ValueError("Commit or otherwise resolve source changes before creating a worktree.")
    base=head(root)
    ident=secrets.token_hex(12)
    folder=area/("ugia-"+ident)
    folder.mkdir(mode=0o700)
    checkout=folder/"checkout"
    record={"schema":1,"id":ident,"project":str(root),"base":base,"state":"creating"}
    meta=folder/"manifest.json"
    with meta.open("x",encoding="utf-8") as out:json.dump(record,out)
    # No force, no branch creation, no network. On failure keep metadata for manual recovery.
    git(root,"worktree","add","--detach","--",str(checkout),base)
    if head(checkout)!=base or common(checkout)!=common(root) or status(checkout):
        raise ValueError("New checkout verification failed; preserve for manual review.")
    record["state"]="ready"
    temp=folder/"manifest.new"
    with temp.open("x",encoding="utf-8") as out:json.dump(record,out)
    os.replace(temp,meta)
    return {**record,"checkout":str(checkout)}

def locate(project,area,ident):
    if not isinstance(ident,str) or not IDENT.fullmatch(ident):raise ValueError("Invalid worktree ID.")
    root=validate_repo(project)
    area=workspace(root,area)
    folder=directory(area/("ugia-"+ident))
    meta=folder/"manifest.json"
    if linked(meta) or not meta.is_file() or meta.stat().st_size>8192:raise ValueError("Unsafe worktree manifest.")
    record=json.loads(meta.read_text(encoding="utf-8"))
    if (record.get("schema")!=1 or record.get("id")!=ident or record.get("state")!="ready"
        or record.get("project")!=str(root) or not OID.fullmatch(str(record.get("base","")))):
        raise ValueError("Worktree manifest mismatch or incomplete creation; manual review required.")
    checkout=directory(folder/"checkout")
    if (checkout/".git").is_dir() or linked(checkout/".git") or not (checkout/".git").is_file():
        raise ValueError("Not a managed linked checkout.")
    if common(checkout)!=common(root) or head(checkout)!=record["base"]:
        raise ValueError("Worktree identity or base changed; manual review required.")
    _,code=git(checkout,"symbolic-ref","-q","HEAD",allow=(0,1))
    if code!=1:raise ValueError("Worktree no longer detached.")
    # Check Git's registered path, not only the .git pointer.
    listing=git(root,"worktree","list","--porcelain","-z")[0].split("\0")
    registered=[Path(x[9:]).resolve() for x in listing if x.startswith("worktree ")]
    if checkout not in registered:raise ValueError("Worktree not registered by Git.")
    return root,folder,checkout,record

def inspect(project,area,ident):
    root,folder,checkout,record=locate(project,area,ident)
    before=status(checkout,ignored=True)
    diff=git(checkout,"diff","--no-ext-diff","--no-textconv","--no-renames","HEAD","--")[0]
    after=status(checkout,ignored=True)
    if before!=after:raise ValueError("Worktree changed during inspection; retry after stopping edits.")
    return {**record,"checkout":str(checkout),"status":after,"tracked_diff":diff,
            "source_head":head(root),"source_base_unchanged":head(root)==record["base"],
            "warning":"Review only. Untracked files appear in status, not diff; no merge or patch application. Stop concurrent edits before review."}

def remove_clean(project,area,ident,approved=False):
    if approved is not True:raise ValueError("Explicit operator approval required.")
    root,folder,checkout,record=locate(project,area,ident)
    if status(checkout,ignored=True):raise ValueError("Worktree contains changes or ignored/untracked files; preserve it.")
    git(root,"worktree","remove","--",str(checkout))
    # Keep manifest as audit/recovery record; never recursively delete workspace contents.
    return {"id":ident,"removed":True,"manifest":str(folder/"manifest.json")}
