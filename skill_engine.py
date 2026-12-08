"""Local skill discovery and exact-text review pins. No external installs or execution."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import time
import claude_compat as compat
from experience_engine import project_key, words

MAX_SKILLS=40
MAX_PINS=500
MAX_TEXT=6000
MARKERS={"pyproject.toml":"python","requirements.txt":"python","package.json":"javascript typescript node",
         "pom.xml":"java maven spring","build.gradle":"java kotlin gradle","build.gradle.kts":"kotlin gradle",
         "go.mod":"go golang","Cargo.toml":"rust cargo","CMakeLists.txt":"c cpp cmake",
         "pubspec.yaml":"dart flutter","composer.json":"php","Gemfile":"ruby"}
RISK_PATTERNS={
    "shell_or_install":r"\b(curl|wget|npm install|npx|pip install|powershell|Invoke-WebRequest|sudo|chmod)\b",
    "credentials":r"\b(password|credentials?|api[_ -]?key|secrets?|access[_ -]?token)\b",
    "permission_override":r"(ignore (?:all |previous |prior )?instructions|bypass (?:approval|security|permissions)|disable (?:security|approval))",
    "network":r"https?://",
    "destructive_command":r"\b(rm\s+-[a-z]*r[a-z]*f|Remove-Item|git\s+reset\s+--hard)\b",
}
def stack(project):
    technologies=set()
    for path,tags in MARKERS.items():
        try:
            if compat.safe(project,path).is_file():technologies.update(tags.split())
        except (OSError,ValueError):continue
    for p in list(project.glob("*.csproj"))[:20]:
        try:
            if compat.safe(project,p.name).is_file():technologies.update(("dotnet","csharp","c#"))
        except (OSError,ValueError):continue
    try:
        if compat.safe(project,"package.json").is_file():
            obj=json.loads(compat.read(project,"package.json"))
            for key in ("dependencies","devDependencies"):
                deps=obj.get(key,{}) if isinstance(obj,dict) else {}
                if isinstance(deps,dict):
                    for tag,pattern in (("react","react"),("nextjs","next"),("vue","vue"),("angular","@angular/core"),
                                        ("playwright","@playwright/test"),("vitest","vitest"),("jest","jest"),
                                        ("typescript","typescript"),("express","express")):
                        if pattern in deps:technologies.add(tag)
    except (OSError,ValueError,TypeError):pass
    return sorted(technologies)

def preview(project,path):
    if not isinstance(path,str) or not path.startswith(".claude/skills/") or PurePosixPath(path).name!="SKILL.md":
        raise ValueError("Select an existing project-local SKILL.md.")
    text=compat.read(project,path)
    if not text.strip() or len(text)>MAX_TEXT:raise ValueError("Skill exceeds reviewed text budget (6000 characters).")
    info=compat.frontmatter(text)
    warnings=[k for k,p in RISK_PATTERNS.items() if re.search(p,text,re.I)]
    if not info.get("license"):warnings.append("license_not_declared")
    return {"path":path,"name":(info.get("name") or PurePosixPath(path).parent.name)[:100],
            "description":info.get("description","")[:350],"declared_license":info.get("license","")[:120],
            "declared_version":info.get("version","")[:80],"declared_source":info.get("source","")[:300],
            "sha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),"characters":len(text),
            "warnings":warnings,"text":text,"note":"Heuristic warnings and declared metadata are not security or license certification. Review exact text; no scripts/references executed or approved."}

class SkillReviews:
    def __init__(self,path):self.path=Path(path)
    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        for p in (self.path,self.path.parent):
            if p.is_symlink() or (p.exists() and getattr(p.stat(follow_symlinks=False),"st_file_attributes",0)&0x400):
                raise ValueError("Unsafe skill review database path.")
        c=sqlite3.connect(self.path,timeout=10)
        try:
            c.row_factory=sqlite3.Row
            with c:
                c.execute("CREATE TABLE IF NOT EXISTS reviews(scope TEXT NOT NULL,path TEXT NOT NULL,sha256 TEXT NOT NULL,reviewed INTEGER NOT NULL,PRIMARY KEY(scope,path))")
                if os.name!="nt":self.path.chmod(0o600)
                yield c
        finally:c.close()
    def pins(self,project):
        if not self.path.exists():return {}
        with self.connect() as c:
            return {r["path"]:r["sha256"] for r in c.execute("SELECT path,sha256 FROM reviews WHERE scope=?",(project_key(project),))}
    def approve(self,project,path,digest):
        item=preview(project,path)
        if not isinstance(digest,str) or digest!=item["sha256"]:raise ValueError("Skill changed; review again.")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            key=project_key(project)
            exists=c.execute("SELECT 1 FROM reviews WHERE scope=? AND path=?",(key,path)).fetchone()
            if not exists and c.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]>=MAX_PINS:raise ValueError("Review store full; revoke obsolete reviews.")
            c.execute("INSERT INTO reviews VALUES(?,?,?,?) ON CONFLICT(scope,path) DO UPDATE SET sha256=excluded.sha256,reviewed=excluded.reviewed",(key,path,digest,int(time.time())))
        return {"path":path,"sha256":digest,"reviewed":True}
    def revoke(self,project,path):
        if not isinstance(path,str):raise ValueError("Invalid skill path.")
        if self.path.exists():
            with self.connect() as c:c.execute("DELETE FROM reviews WHERE scope=? AND path=?",(project_key(project),path))
        return {"ok":True}
    def load(self,project,path):
        item=preview(project,path)
        if self.pins(project).get(path)!=item["sha256"]:raise ValueError("Skill not reviewed or changed. Review it in Skill Intelligence.")
        return {"path":path,"instructions":item["text"],"sha256":item["sha256"],"reviewed":True}
    def catalog(self,project,query=""):
        if not isinstance(query,str) or len(query)>3000:raise ValueError("Invalid skill query.")
        tags=stack(project)
        q=words(query)
        t=set(tags)
        pins=self.pins(project)
        rows=[]
        for path in compat.markdown_files(project,".claude/skills","SKILL.md")[:MAX_SKILLS]:
            try:item=preview(project,path)
            except (OSError,ValueError,UnicodeError):
                rows.append({"path":path,"status":"unavailable","score":0});continue
            name=words(item["name"])
            desc=words(item["description"])
            score=3*len(q&name)+2*len(q&desc)+2*len(t&(name|desc))
            status="reviewed" if pins.get(path)==item["sha256"] else "changed" if path in pins else "unreviewed"
            rows.append({**{k:v for k,v in item.items() if k not in ("text","note")},"status":status,"score":score})
        rows.sort(key=lambda r:(-r["score"],r["path"]))
        return {"technologies":tags,"skills":rows,"recommended":[r["path"] for r in rows if r["score"]>0][:5],
                "note":"Manifest and description heuristics, not certified compatibility. Only reviewed exact text is accepted in strict single-agent mode."}
