"""Explicit local checkpoints; restart a fresh run, never restore permissions."""
import json
from contextlib import contextmanager
from pathlib import Path
import os
import secrets
import sqlite3
import time

MAX_RECORDS=30
TTL=30*86400
class Checkpoints:
    def __init__(self,path):
        self.path=Path(path)
    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        if self.path.is_symlink():raise ValueError("Checkpoint database must not be a symlink.")
        c=sqlite3.connect(self.path,timeout=10)
        try:
            c.row_factory=sqlite3.Row
            with c:
                c.execute("CREATE TABLE IF NOT EXISTS checkpoints(id TEXT PRIMARY KEY, created INTEGER NOT NULL, project TEXT NOT NULL, payload TEXT NOT NULL)")
                if os.name!="nt":self.path.chmod(0o600)
                yield c
        finally:
            c.close()
    def save(self,project,objective,plan,events,summary):
        # Deliberately omit raw tool outputs, pending proposals, tokens and credentials.
        # Objective/summary/event paths are user/project data and may still be sensitive.
        data={"objective":str(objective)[:3000],"plan":[str(x)[:300] for x in plan[:6]],
              "events":[{"step":e.get("step"),"action":str(e.get("action",""))[:80],
                         "detail":str(e.get("detail",""))[:400]} for e in events[-30:]],
              "summary":str(summary)[:5000]}
        identifier=secrets.token_urlsafe(18)
        with self.connect() as c:
            c.execute("DELETE FROM checkpoints WHERE created<?",(int(time.time())-TTL,))
            c.execute("INSERT INTO checkpoints VALUES(?,?,?,?)",(identifier,int(time.time()),project,json.dumps(data,ensure_ascii=False)))
            c.execute("DELETE FROM checkpoints WHERE id IN (SELECT id FROM checkpoints ORDER BY created DESC,rowid DESC LIMIT -1 OFFSET ?)",(MAX_RECORDS,))
        return {"id":identifier}
    def list(self):
        if not self.path.exists():return []
        with self.connect() as c:
            rows=c.execute("SELECT id,created,project,payload FROM checkpoints WHERE created>=? ORDER BY created DESC,rowid DESC",(int(time.time())-TTL,)).fetchall()
        return [{"id":r["id"],"created":r["created"],"project":r["project"],"objective":json.loads(r["payload"])["objective"][:120]} for r in rows]
    def get(self,id):
        if not isinstance(id,str) or len(id)>100:raise ValueError("Invalid checkpoint.")
        if not self.path.exists():raise ValueError("Checkpoint not found.")
        with self.connect() as c:
            row=c.execute("SELECT * FROM checkpoints WHERE id=? AND created>=?",(id,int(time.time())-TTL)).fetchone()
        if not row:raise ValueError("Checkpoint missing or expired.")
        return {"project":row["project"],**json.loads(row["payload"])}
    def delete(self,id):
        if not isinstance(id,str) or len(id)>100:raise ValueError("Invalid checkpoint.")
        if self.path.exists():
            with self.connect() as c:c.execute("DELETE FROM checkpoints WHERE id=?",(id,))
        return {"ok":True}
