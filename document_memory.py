"""Reviewed public excerpts, local project-scoped retrieval. No network or embeddings."""
from contextlib import contextmanager
import hashlib
import math
import os
from pathlib import Path
import secrets
import sqlite3
import time

from experience_engine import project_key, words
import web_knowledge as web

MAX_PROJECT=100
MAX_TOTAL=500
MAX_EXCERPT=2600
TTL=90*86400
STALE=7*86400

def fingerprint(doc):
    return hashlib.sha256(doc["excerpt"].encode("utf-8")).hexdigest()

def validate(doc):
    if not isinstance(doc,dict):raise ValueError("Invalid reviewed document.")
    url=doc.get("url")
    web.parse_url(url)
    excerpt=doc.get("excerpt")
    fetched=doc.get("fetched_at")
    reader=doc.get("reader")
    if not isinstance(excerpt,str) or not excerpt.strip() or len(excerpt)>MAX_EXCERPT or "\x00" in excerpt:
        raise ValueError("Invalid public excerpt.")
    if type(fetched) is not int or fetched<int(time.time())-TTL or fetched>int(time.time())+60:
        raise ValueError("Document timestamp unavailable or expired; fetch again.")
    if reader not in ("direct","firecrawl-local") or type(doc.get("truncated")) is not bool:
        raise ValueError("Missing document provenance.")
    return {"url":url,"excerpt":excerpt,"fetched_at":fetched,"reader":reader,
            "truncated":doc["truncated"],"sha256":fingerprint(doc)}

def snippet(text,query):
    # Overlapping windows, choose relevant passage rather than first characters.
    spans=[text[i:i+900] for i in range(0,len(text),650)]
    return max(spans,key=lambda s:len(words(s)&query)) if spans else ""

class Documents:
    def __init__(self,path):
        self.path=Path(path)
    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        for p in (self.path,self.path.parent):
            if p.is_symlink() or (p.exists() and getattr(p.stat(follow_symlinks=False),"st_file_attributes",0)&0x400):
                raise ValueError("Unsafe document database path.")
        c=sqlite3.connect(self.path,timeout=10)
        try:
            c.row_factory=sqlite3.Row
            with c:
                c.execute("""CREATE TABLE IF NOT EXISTS documents(
                    id TEXT PRIMARY KEY,scope TEXT NOT NULL,url TEXT NOT NULL,
                    excerpt TEXT NOT NULL,sha256 TEXT NOT NULL,fetched_at INTEGER NOT NULL,
                    reader TEXT NOT NULL,truncated INTEGER NOT NULL,
                    saved_at INTEGER NOT NULL,UNIQUE(scope,url))""")
                if os.name!="nt":self.path.chmod(0o600)
                yield c
        finally:c.close()
    def save(self,project,doc,expected):
        row=validate(doc)
        if expected!=row["sha256"]:raise ValueError("Reviewed excerpt changed; inspect it again.")
        scope=project_key(project)
        now=int(time.time())
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("DELETE FROM documents WHERE fetched_at<?",(now-TTL,))
            previous=c.execute("SELECT id,fetched_at FROM documents WHERE scope=? AND url=?",(scope,row["url"])).fetchone()
            if previous and previous["fetched_at"]>row["fetched_at"]:
                raise ValueError("A newer reviewed document already exists.")
            if not previous:
                if c.execute("SELECT COUNT(*) FROM documents").fetchone()[0]>=MAX_TOTAL or c.execute("SELECT COUNT(*) FROM documents WHERE scope=?",(scope,)).fetchone()[0]>=MAX_PROJECT:
                    raise ValueError("Document store full; remove obsolete documents.")
            ident=previous["id"] if previous else secrets.token_urlsafe(18)
            c.execute("""INSERT INTO documents VALUES(?,?,?,?,?,?,?,?,?)
                ON CONFLICT(scope,url) DO UPDATE SET excerpt=excluded.excerpt,sha256=excluded.sha256,
                fetched_at=excluded.fetched_at,reader=excluded.reader,truncated=excluded.truncated,saved_at=excluded.saved_at""",
                (ident,scope,row["url"],row["excerpt"],row["sha256"],row["fetched_at"],row["reader"],int(row["truncated"]),now))
        return {"id":ident,"sha256":row["sha256"]}
    def rows(self,project):
        if not self.path.exists():return []
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT id,url,excerpt,sha256,fetched_at,reader,truncated,saved_at FROM documents WHERE scope=? ORDER BY fetched_at DESC,id",(project_key(project),))]
    def decorate(self,row):
        age=max(0,int(time.time())-row["fetched_at"])
        return {**row,"truncated":bool(row["truncated"]),"stale":age>STALE,"expired":age>TTL}
    def list(self,project):
        return [self.decorate({k:v for k,v in row.items() if k!="excerpt"}) for row in self.rows(project)]
    def read(self,project,ident):
        if not isinstance(ident,str):raise ValueError("Invalid document ID.")
        for row in self.rows(project):
            if row["id"]==ident:
                if fingerprint(row)!=row["sha256"]:raise ValueError("Stored excerpt hash mismatch.")
                return self.decorate(row)
        raise ValueError("Document not found in this project.")
    def delete(self,project,ident):
        if not isinstance(ident,str):raise ValueError("Invalid document ID.")
        if self.path.exists():
            with self.connect() as c:c.execute("DELETE FROM documents WHERE scope=? AND id=?",(project_key(project),ident))
        return {"ok":True}
    def retrieve(self,project,query,exclude=(),limit=2):
        q=words(query)
        if not q or limit<=0:return []
        candidates=[]
        for row in self.rows(project):
            if row["url"] in exclude or time.time()-row["fetched_at"]>TTL or fingerprint(row)!=row["sha256"]:continue
            u=words(row["url"])
            body=words(row["excerpt"])
            if q&(u|body):candidates.append((row,u,body))
        # Rare-term weighting over bounded matching documents. No FTS extension required.
        counts={w:sum(w in u or w in body for _,u,body in candidates) for w in q}
        ranked=[]
        for row,u,body in candidates:
            score=sum(math.log(1+(len(candidates)+1)/(1+counts[w]))*(2 if w in u else 1) for w in q&(u|body))
            ranked.append((score,row))
        ranked.sort(key=lambda t:(-t[0],-t[1]["fetched_at"],t[1]["url"]))
        return [{"url":r["url"],"excerpt":snippet(r["excerpt"],q),"fetched_at":r["fetched_at"],
                 "reader":r["reader"],"sha256":r["sha256"],"stale":time.time()-r["fetched_at"]>STALE,
                 "truncated":True,"source":"reviewed_local_memory"} for _,r in ranked[:min(2,limit)]]
