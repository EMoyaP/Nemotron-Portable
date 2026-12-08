"""Conservative empirical strategy recommendations from explicitly reviewed local team runs."""
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
from statistics import median
import time
from experience_engine import project_key

KINDS=("code_review","qa_analysis","architecture","debugging","general")
MAX_ROWS=500
TTL=90*86400
POLICY="team-policy-v1"

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def profile_key(profile):
    if not isinstance(profile,dict) or profile.get("slots")!=2 or profile.get("runtime_tag")!="b12973":
        raise ValueError("Strategy comparison requires the standard two-slot launcher.")
    hashes=profile.get("model_hashes")
    if not isinstance(hashes,list) or len(hashes)!=3 or any(not isinstance(h,str) or not re.fullmatch(r"[a-fA-F0-9]{64}",h) for h in hashes):
        raise ValueError("Model identity unavailable.")
    if not profile.get("cpu") or not profile.get("gpu"):
        raise ValueError("Hardware identity unavailable.")
    return digest([POLICY,profile])

def task_kind(kind):
    if kind not in KINDS:raise ValueError("Invalid reviewed task category.")
    return kind

def make_record(team,profile,kind,revision,accepted):
    task_kind(kind)
    if type(accepted) is not bool:raise ValueError("Explicit quality judgment required.")
    if not isinstance(revision,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,119}",revision):
        raise ValueError("Use the same explicit project revision label for comparisons.")
    if team.state not in ("finished","failed") or team.mode not in ("auto","sequential"):
        raise ValueError("Rate a finished or failed team, not active/cancelled work.")
    seconds=team.metrics.get("wall_seconds_sum")
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 0<seconds<10**7:
        raise ValueError("Measured round time unavailable.")
    complete=(team.state=="finished" and len(team.workers)==team.count and
              all(r.state=="finished" for _,_,r in team.workers) and not team.metrics.get("failures"))
    if accepted and not complete:raise ValueError("Cannot mark incomplete or failed team accepted.")
    peak=team.metrics.get("peak_concurrent",0)
    if type(peak) is not int or not 0<=peak<=2:raise ValueError("Invalid observed concurrency.")
    return {"scope":project_key(team.project),"profile":profile_key(profile),"kind":kind,
            "case_key":digest([revision,team.objective,team.instructions,team.count]),
            "run_key":digest(team.id),"mode":team.mode,"accepted":int(accepted),
            "seconds":float(seconds),"peak":peak,"created":int(time.time())}

def recommendation(rows):
    by={}
    for row in rows:
        by.setdefault(row["case_key"],{}).setdefault(row["mode"],[]).append(row)
    paired=[v for v in by.values() if set(v)=={"auto","sequential"}]
    out={"matched_cases":len(paired),"total_records":len(rows),"recommended_mode":None,
         "reason":"insufficient_matched_cases","speed_ratio":None}
    if len(paired)<3:return out
    def rate(mode):
        vals=[r["accepted"] for p in paired for r in p[mode]]
        return (sum(vals)+1)/(len(vals)+2)
    a,s=rate("auto"),rate("sequential")
    out.update({"auto_smoothed_acceptance":round(a,3),"serial_smoothed_acceptance":round(s,3)})
    ratios=[]
    for p in paired:
        aa=[r["seconds"] for r in p["auto"] if r["accepted"]]
        ss=[r["seconds"] for r in p["sequential"] if r["accepted"]]
        if not aa or not ss:
            out["reason"]="missing_accepted_comparison";return out
        ratios.append(median(ss)/median(aa))
    ratio=median(ratios)
    out["speed_ratio"]=round(ratio,3)
    parallel_observed=any(r["peak"]>=2 for p in paired for r in p["auto"])
    if a>=s and ratio>=1.15 and parallel_observed:
        out.update(recommended_mode="auto",reason="observed_gain_without_lower_reviewed_quality")
    else:
        out.update(recommended_mode="sequential",reason="no_clear_parallel_gain_or_quality_guard")
    return out

class Learning:
    def __init__(self,path):self.path=Path(path)
    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        for p in (self.path,self.path.parent):
            if p.is_symlink() or (p.exists() and getattr(p.stat(follow_symlinks=False),"st_file_attributes",0)&0x400):
                raise ValueError("Unsafe strategy database path.")
        c=sqlite3.connect(self.path,timeout=10)
        try:
            c.row_factory=sqlite3.Row
            with c:
                c.execute("""CREATE TABLE IF NOT EXISTS feedback(
                    scope TEXT NOT NULL,profile TEXT NOT NULL,kind TEXT NOT NULL,case_key TEXT NOT NULL,
                    run_key TEXT PRIMARY KEY,mode TEXT NOT NULL,accepted INTEGER NOT NULL,
                    seconds REAL NOT NULL,peak INTEGER NOT NULL,created INTEGER NOT NULL)""")
                if os.name!="nt":self.path.chmod(0o600)
                yield c
        finally:c.close()
    def record(self,team,profile,kind,revision,accepted):
        row=make_record(team,profile,kind,revision,accepted)
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("DELETE FROM feedback WHERE created<?",(int(time.time())-TTL,))
            old=c.execute("SELECT * FROM feedback WHERE run_key=?",(row["run_key"],)).fetchone()
            if old:
                if any(old[k]!=row[k] for k in ("scope","profile","kind","case_key","mode")):
                    raise ValueError("Run already recorded under another comparison identity.")
                c.execute("UPDATE feedback SET accepted=? WHERE run_key=?",(row["accepted"],row["run_key"]))
            else:
                if c.execute("SELECT COUNT(*) FROM feedback").fetchone()[0]>=MAX_ROWS:raise ValueError("Strategy store full; clear obsolete feedback.")
                c.execute("INSERT INTO feedback VALUES(:scope,:profile,:kind,:case_key,:run_key,:mode,:accepted,:seconds,:peak,:created)",row)
        return {"ok":True,"accepted":accepted}
    def recommend(self,project,profile,kind):
        task_kind(kind)
        key=profile_key(profile)
        rows=[]
        if self.path.exists():
            with self.connect() as c:
                rows=[dict(r) for r in c.execute("SELECT * FROM feedback WHERE scope=? AND profile=? AND kind=? AND created>=?",
                    (project_key(project),key,kind,int(time.time())-TTL))]
        return {**recommendation(rows),"kind":kind,"policy":POLICY,
                "note":"Observational, human-reviewed matched tasks. Not controlled causal evidence or neural training. No configuration automatically applied."}
    def clear(self,project):
        if self.path.exists():
            with self.connect() as c:c.execute("DELETE FROM feedback WHERE scope=?",(project_key(project),))
        return {"ok":True}
