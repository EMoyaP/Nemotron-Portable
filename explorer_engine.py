"""Bounded read-only local workspace browsing. No inference or external dependency."""
import os
from pathlib import Path, PureWindowsPath
import re
import stat
from edits import BLOCKED, SECRET, linked, snapshot, MAX_BYTES, target

MAX_SCAN=4000
MAX_ROWS=200
MAX_DEPTH=24
EXCLUDED=BLOCKED|{"target","obj","bin","coverage"}

def directory(root,rel=""):
    root=Path(root)
    if not root.is_absolute() or any(linked(p) for p in (root,*root.parents)) or not root.is_dir():
        raise ValueError("Unsafe workspace directory.")
    if not isinstance(rel,str) or len(rel)>240:raise ValueError("Invalid directory path.")
    if not rel:return root
    parts=rel.split("/")
    if len(parts)>MAX_DEPTH or any(not p or p.startswith(".") or p.endswith((" ",".")) or
        not re.fullmatch(r"[\w .()-]+",p) or PureWindowsPath(p).is_reserved() or
        p.lower() in EXCLUDED or SECRET.search(p) for p in parts):
        raise ValueError("Excluded directory.")
    p=root
    for part in parts:
        p=p/part
        if linked(p) or not p.is_dir():raise ValueError("Not a safe directory.")
    if p.resolve()!=p or not p.is_relative_to(root):raise ValueError("Outside workspace.")
    return p

def entry(root,item):
    name=item.name
    if name.startswith(".") or name.lower() in EXCLUDED or SECRET.search(name):return None
    p=Path(item.path);rel=p.relative_to(root).as_posix()
    if len(rel)>240 or len(p.relative_to(root).parts)>MAX_DEPTH:return None
    try:
        if linked(p):return None
        info=p.stat(follow_symlinks=False)
        if stat.S_ISDIR(info.st_mode):
            directory(root,rel)
            return {"name":name,"path":rel,"kind":"directory"}
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:return None
        target(root,rel)
        return {"name":name,"path":rel,"kind":"file","bytes":info.st_size,
                "previewable":info.st_size<=MAX_BYTES}
    except (OSError,ValueError):return None

def listing(root,rel=""):
    root=directory(root);parent=directory(root,rel)
    rows=[];scanned=0;limited=False
    with os.scandir(parent) as entries:
        for item in entries:
            if scanned>=MAX_SCAN:limited=True;break
            scanned+=1
            row=entry(root,item)
            if row is not None:rows.append(row)
    rows.sort(key=lambda r:(r["kind"]!="directory",r["name"].casefold(),r["name"]))
    return {"directory":rel,"entries":rows[:MAX_ROWS],"limited":limited or len(rows)>MAX_ROWS,"scanned":scanned}

def search(root,query):
    if not isinstance(query,str) or not 1<=len(query.strip())<=120 or any(ord(c)<32 for c in query):
        raise ValueError("Enter a file name or relative path (1–120 characters).")
    root=directory(root);query=query.strip().casefold()
    rows=[];stack=[""];scanned=0;limited=False
    while stack and scanned<MAX_SCAN:
        rel=stack.pop()
        try:
            with os.scandir(directory(root,rel)) as entries:
                for item in entries:
                    if scanned>=MAX_SCAN:limited=True;break
                    scanned+=1
                    row=entry(root,item)
                    if row is None:continue
                    if row["kind"]=="directory":stack.append(row["path"])
                    elif query in row["path"].casefold():rows.append(row)
        except (OSError,ValueError):limited=True
    rows.sort(key=lambda r:(r["name"].casefold()!=query,
                           not r["name"].casefold().startswith(query),len(r["path"]),r["path"].casefold()))
    return {"entries":rows[:80],"scanned":scanned,"limited":limited or bool(stack) or len(rows)>80}

def preview(root,rel):
    root=directory(root)
    p=target(root,rel)
    directory(root,p.parent.relative_to(root).as_posix() if p.parent!=root else "")
    if not p.is_file() or p.stat(follow_symlinks=False).st_nlink!=1:
        raise ValueError("Not an eligible regular file.")
    digest,content=snapshot(p)
    if digest is None or "\x00" in content:raise ValueError("Not supported UTF-8 text.")
    return {"path":rel,"sha256":digest,"content":content,"bytes":len(content.encode("utf-8")),
            "lines":len(content.splitlines()),"read_only":True}
