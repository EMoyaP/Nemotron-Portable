"""Opt-in local, human-curated lessons. Retrieval and feedback, not weight training."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
import unicodedata

MAX_LESSONS=200
TTL=180*86400
STOP=set("the and for with from this that para con una uno las los del por que como este esta sobre una aplicación app crear create use using".split())
def words(s):
    s=unicodedata.normalize("NFKD",s.casefold())
    s="".join(c for c in s if not unicodedata.combining(c))
    return {w for w in re.findall(r"[a-z0-9_]{2,64}",s) if w not in STOP}
def project_key(project):
    return hashlib.sha256(os.path.normcase(str(Path(project).resolve())).encode()).hexdigest()
def bounded_text(value,n):
    if not isinstance(value,str) or not value.strip() or len(value)>n or any(ord(c)<32 and c not in "\n\t" for c in value):
        raise ValueError("Invalid lesson text.")
    return value.strip()

class Experiences:
    def __init__(self,path):
        self.path=Path(path)
    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        if self.path.is_symlink() or self.path.parent.is_symlink():
            raise ValueError("Unsafe experience database path.")
        c=sqlite3.connect(self.path,timeout=10)
        try:
            c.row_factory=sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
            with c:
                c.execute("CREATE TABLE IF NOT EXISTS lessons(id TEXT PRIMARY KEY, scope TEXT NOT NULL, created INTEGER NOT NULL, title TEXT NOT NULL, lesson TEXT NOT NULL)")
                c.execute("CREATE TABLE IF NOT EXISTS feedback(lesson TEXT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE, run TEXT NOT NULL, helpful INTEGER NOT NULL CHECK(helpful IN (0,1)), PRIMARY KEY(lesson,run))")
                if os.name!="nt":self.path.chmod(0o600)
                yield c
        finally:c.close()
    def save(self,project,title,lesson,shared=False):
        if type(shared) is not bool:raise ValueError("Invalid shared scope.")
        title=bounded_text(title,100)
        lesson=bounded_text(lesson,600)
        scope="shared" if shared else project_key(project)
        ident=secrets.token_urlsafe(18)
        now=int(time.time())
        with self.connect() as c:
            c.execute("DELETE FROM lessons WHERE created<?",(now-TTL,))
            if c.execute("SELECT COUNT(*) FROM lessons").fetchone()[0]>=MAX_LESSONS:
                raise ValueError("Experience store full; delete obsolete lessons.")
            c.execute("INSERT INTO lessons VALUES(?,?,?,?,?)",(ident,scope,now,title,lesson))
        return {"id":ident}
    def list(self,project,shared=False):
        if type(shared) is not bool:raise ValueError("Invalid shared scope.")
        if not self.path.exists():return []
        key=project_key(project)
        with self.connect() as c:
            rows=c.execute("""SELECT l.id,l.scope,l.created,l.title,l.lesson,
                COALESCE(SUM(f.helpful),0) AS helpful,COUNT(f.lesson) AS votes
                FROM lessons l LEFT JOIN feedback f ON f.lesson=l.id
                WHERE l.created>=? AND (l.scope=? OR (? AND l.scope='shared'))
                GROUP BY l.id ORDER BY l.created DESC,l.id""",(int(time.time())-TTL,key,int(shared))).fetchall()
        return [dict(id=r["id"],shared=r["scope"]=="shared",title=r["title"],lesson=r["lesson"],
                     helpful=r["helpful"],votes=r["votes"],created=r["created"]) for r in rows]
    def retrieve(self,project,objective,shared=False):
        query=words(objective)
        if not query:return []
        ranked=[]
        for row in self.list(project,shared):
            title=words(row["title"])
            body=words(row["lesson"])
            overlap=query&(title|body)
            if not overlap:continue
            # Smoothed empirical helpfulness, never overrides lexical relevance.
            utility=(row["helpful"]+1)/(row["votes"]+2)
            relevance=(2*len(query&title)+len(overlap))/len(query)
            score=relevance*(0.5+utility)
            ranked.append((score,row))
        ranked.sort(key=lambda t:(-t[0],-t[1]["created"],t[1]["id"]))
        return [{"id":r["id"],"title":r["title"],"lesson":r["lesson"],"shared":r["shared"]} for _,r in ranked[:2]]
    def rate(self,project,ident,run_id,helpful,allowed_ids,shared=False):
        if type(helpful) is not bool or not isinstance(ident,str) or ident not in allowed_ids:
            raise ValueError("Rate only a lesson retrieved by this completed run.")
        if not self.path.exists():raise ValueError("Lesson no longer exists.")
        with self.connect() as c:
            row=c.execute("SELECT scope FROM lessons WHERE id=? AND created>=?",(ident,int(time.time())-TTL)).fetchone()
            if not row or (row["scope"]!=project_key(project) and not(shared and row["scope"]=="shared")):
                raise ValueError("Lesson is unavailable in this scope.")
            c.execute("INSERT INTO feedback VALUES(?,?,?) ON CONFLICT(lesson,run) DO UPDATE SET helpful=excluded.helpful",
                      (ident,hashlib.sha256(run_id.encode()).hexdigest(),int(helpful)))
        return {"ok":True}
    def delete(self,project,ident,shared=False):
        if not isinstance(ident,str) or type(shared) is not bool:raise ValueError("Invalid lesson.")
        if self.path.exists():
            with self.connect() as c:
                c.execute("DELETE FROM lessons WHERE id=? AND (scope=? OR (? AND scope='shared'))",(ident,project_key(project),int(shared)))
        return {"ok":True}
