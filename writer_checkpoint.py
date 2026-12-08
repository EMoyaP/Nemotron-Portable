"""Opt-in local SQLite journal for stable writer-team boundaries.
Never serializes an approval, pending edit, model KV cache or tool credentials.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time

from edits import snapshot
from agent_runtime import safe_file
import worktree_engine as w

MAX_RECORDS=30
MAX_PAYLOAD=1024*1024

def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def content_state(checkout,paths):
    rows={}
    for rel in paths:
        path=safe_file(checkout,rel)
        rows[rel]=snapshot(path)[0]
    return rows

class Journal:
    def __init__(self,data):
        self.path=w.directory(data)/"writer-journal.sqlite3"
    @contextmanager
    def connect(self):
        for p in (self.path,Path(str(self.path)+"-journal"),Path(str(self.path)+"-wal"),Path(str(self.path)+"-shm")):
            if w.linked(p) or (p.exists() and not p.is_file()):
                raise ValueError("Unsafe writer journal path.")
        c=sqlite3.connect(self.path,timeout=10)
        try:
            c.row_factory=sqlite3.Row
            c.execute("PRAGMA journal_mode=DELETE")
            c.execute("PRAGMA synchronous=FULL")
            with c:
                c.execute("""CREATE TABLE IF NOT EXISTS writer_runs(
                    id TEXT PRIMARY KEY, project TEXT NOT NULL, revision INTEGER NOT NULL,
                    phase TEXT NOT NULL, updated INTEGER NOT NULL, payload TEXT NOT NULL)""")
                if os.name!="nt":self.path.chmod(0o600)
                yield c
        finally:c.close()
    def encode(self,payload):
        value=json.dumps(payload,ensure_ascii=True,separators=(",",":"),allow_nan=False)
        if len(value.encode("utf-8"))>MAX_PAYLOAD:raise ValueError("Writer journal payload limit exceeded.")
        return value
    def create(self,ident,project,payload):
        value=self.encode(payload)
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT COUNT(*) FROM writer_runs").fetchone()[0]>=MAX_RECORDS:
                raise ValueError("Writer journal full; explicitly delete obsolete checkpoints.")
            c.execute("INSERT INTO writer_runs VALUES(?,?,?,?,?,?)",
                      (ident,str(project),0,"stable",int(time.time()),value))
        return 0
    def get(self,project,ident):
        if not isinstance(ident,str) or not ident or len(ident)>100:raise ValueError("Invalid checkpoint ID.")
        with self.connect() as c:
            row=c.execute("SELECT * FROM writer_runs WHERE id=? AND project=?",(ident,str(project))).fetchone()
            if not row:raise ValueError("Writer checkpoint not found in this project.")
            return {"id":row["id"],"revision":row["revision"],"phase":row["phase"],
                    "updated":row["updated"],"payload":json.loads(row["payload"])}
    def list(self,project):
        with self.connect() as c:
            result=[]
            for row in c.execute("SELECT id,revision,phase,updated,payload FROM writer_runs WHERE project=? ORDER BY updated DESC",(str(project),)):
                p=json.loads(row["payload"])
                result.append({"id":row["id"],"revision":row["revision"],"phase":row["phase"],
                               "updated":row["updated"],"state":p["state"],"objective":p["objective"][:120]})
            return result
    def begin(self,ident,project,revision,phase):
        if phase not in {"round","decision","cancel","resume"}:raise ValueError("Unknown journal phase.")
        with self.connect() as c:
            n=c.execute("UPDATE writer_runs SET revision=revision+1,phase=?,updated=? WHERE id=? AND project=? AND revision=? AND phase='stable'",
                        (phase,int(time.time()),ident,str(project),revision)).rowcount
            if n!=1:raise ValueError("Checkpoint changed or operation interrupted; manual review required.")
        return revision+1
    def finish(self,ident,project,revision,phase,payload):
        value=self.encode(payload)
        with self.connect() as c:
            n=c.execute("UPDATE writer_runs SET revision=revision+1,phase='stable',updated=?,payload=? WHERE id=? AND project=? AND revision=? AND phase=?",
                        (int(time.time()),value,ident,str(project),revision,phase)).rowcount
            if n!=1:raise ValueError("Checkpoint completion not confirmed; preserve worktrees.")
        return revision+1
    def delete(self,project,ident):
        with self.connect() as c:
            n=c.execute("DELETE FROM writer_runs WHERE project=? AND id=?",(str(project),ident)).rowcount
            if n!=1:raise ValueError("Writer checkpoint not found.")
        return {"deleted":True,"worktrees_retained":True}
