"""Session-scoped local workspace authorizations via native operator folder selection.
No HTTP-provided absolute paths or automatic authorization from repository content.
"""
import base64
import ctypes
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading

from edits import linked
from agent_runtime import project_list, select_project
import claude_compat as compat

ID=re.compile(r"^ws-[0-9a-f]{24}$")
MAX_WORKSPACES=20

def directory(value):
    p=Path(value)
    if not p.is_absolute() or p==Path(p.anchor):
        raise ValueError("Select a specific absolute project directory, not a drive root.")
    if os.name=="nt":
        if not re.fullmatch(r"[A-Za-z]:\\",p.anchor) or ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (2,3,6):
            raise ValueError("Only local filesystem drives are supported.")
        if any(":" in part for part in p.parts[1:]):
            raise ValueError("Alternate streams are not supported.")
    if any(linked(q) for q in (p,*p.parents)) or not p.is_dir():
        raise ValueError("Directory missing or contains a symlink/reparse point.")
    p=p.resolve()
    if any(part.lower() in {".git",".ssh",".gnupg",".aws",".azure"} for part in p.parts):
        raise ValueError("Select a project, not a sensitive metadata folder.")
    return p

def native_pick(script):
    if os.name!="nt":raise ValueError("Native folder picker currently requires interactive Windows.")
    system=Path(os.environ.get("SYSTEMROOT",r"C:\Windows"))
    exe=system/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    if not exe.is_file() or not script.is_file():raise ValueError("Native picker unavailable.")
    result=subprocess.run([str(exe),"-NoProfile","-NonInteractive","-STA","-File",str(script)],
                          stdin=subprocess.DEVNULL,capture_output=True,timeout=180,
                          shell=False,check=False)
    if result.returncode==2:return None
    if result.returncode!=0 or len(result.stdout)>16384:
        raise ValueError("Native folder selection failed. Use the installed interactive launcher.")
    try:return base64.b64decode(result.stdout.strip(),validate=True).decode("utf-8")
    except (ValueError,UnicodeError) as exc:raise ValueError("Invalid native folder selection.") from exc

class Workspaces:
    def __init__(self,root,data,base):
        self.root=Path(root)
        self.data=Path(data).resolve()
        self.base=Path(base).resolve()
        self.items={}
        self.lock=threading.RLock()
        self.picker_lock=threading.Lock()
    def validate(self,value):
        p=directory(value)
        home=Path.home().resolve()
        protected=[self.data,self.base]
        if os.name=="nt":
            protected.extend(Path(os.environ[k]).resolve() for k in ("SYSTEMROOT","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMDATA") if os.environ.get(k))
        if p==home or p in home.parents or any(p==q or p.is_relative_to(q) or q.is_relative_to(p) for q in protected):
            raise ValueError("Select a dedicated project folder outside application, data and system directories.")
        return p
    def pick(self,approved=False):
        if approved is not True:raise ValueError("Explicit local folder selection required.")
        if not self.picker_lock.acquire(blocking=False):raise ValueError("Folder selection already open.")
        try:
            value=native_pick(self.base/"installer"/"pick-workspace.ps1")
            if value is None:return {"cancelled":True}
            p=self.validate(value)
            with self.lock:
                for ident,existing in self.items.items():
                    if existing==p:return {"id":ident,"label":str(p)}
                if len(self.items)>=MAX_WORKSPACES:raise ValueError("Session workspace limit reached; restart Studio.")
                ident="ws-"+secrets.token_hex(12)
                self.items[ident]=p
                return {"id":ident,"label":str(p)}
        finally:self.picker_lock.release()
    def args(self,ident):
        if not isinstance(ident,str):raise ValueError("Select an authorized project.")
        if ID.fullmatch(ident):
            with self.lock:
                p=self.items.get(ident)
            if p is None:raise ValueError("Workspace not authorized in this session; reopen the folder.")
            if self.validate(p)!=p:raise ValueError("Workspace identity changed.")
            return p,"."
        return self.root,ident
    def resolve(self,ident):
        root,rel=self.args(ident)
        return select_project(root,rel)
    def rows(self):
        rows=[{"id":name,"label":"Proyectos locales" if name=="." else name} for name in project_list(self.root)]
        with self.lock:
            for ident,p in self.items.items():
                try:self.validate(p)
                except (OSError,ValueError):continue
                rows.append({"id":ident,"label":str(p)})
        return rows
    def qa_projects(self):
        rows=compat.projects(self.root)
        for row in self.rows():
            ident=row["id"]
            if not ID.fullmatch(ident):continue
            try:
                p=self.resolve(ident)
                if any(compat.safe(p,n).exists() for n in ("CLAUDE.md","AGENTS.md",".claude",".mcp.json")):rows.append(ident)
            except (OSError,ValueError):continue
        return rows
    def identifier(self,p):
        p=Path(p).resolve()
        with self.lock:
            for ident,path in self.items.items():
                if p==path:return ident
        if p==self.root.resolve() or p.is_relative_to(self.root.resolve()):
            return p.relative_to(self.root.resolve()).as_posix()
        raise ValueError("Project not authorized in this session.")
