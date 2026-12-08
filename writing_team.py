"""Explicit operator-assigned worktree writers. No merge, shell or external tools."""
import json
from pathlib import Path
import threading

from agent_runtime import AgentRun, FINAL, safe_file, text_value
from agent_team import Team, MAX_WORKERS
import claude_compat as compat
import worktree_engine as w
from writer_checkpoint import Journal, content_state, digest

ALLOWED={"plan","list","search","read","read_lines","repo_map","repo_query","repo_impact",
         "skill_suggest","build_detect","syntax","scope","skills","load_skill","finish","edit","patch"}
TERMINAL={"finished","incomplete","cancelled","failed"}

def task_specs(root,tasks):
    if not isinstance(tasks,list) or not 2<=len(tasks)<=MAX_WORKERS:
        raise ValueError("Assign two to five independent tasks.")
    specs=[]; roles=set(); seen=[]
    for item in tasks:
        if not isinstance(item,dict) or set(item)!={"role","objective","paths"}:
            raise ValueError("Each task needs role, objective and exact relative paths.")
        role=text_value(item["role"],80,"role")
        goal=text_value(item["objective"],800,"task objective")
        paths=item["paths"]
        if role.casefold() in roles:raise ValueError("Duplicate role.")
        roles.add(role.casefold())
        if not isinstance(paths,list) or not 1<=len(paths)<=8:
            raise ValueError("Assign one to eight exact files per task.")
        checked=[]
        for path in paths:
            path=text_value(path,240,"assigned file")
            p=safe_file(root,path)
            if p.exists() and not p.is_file():raise ValueError("Assigned path is not a file.")
            key=path.casefold()
            if any(key==old or key.startswith(old+"/") or old.startswith(key+"/") for old in seen):
                raise ValueError("Overlapping file assignments, including case or parent paths: "+path)
            seen.append(key);checked.append(path)
        specs.append({"role":role,"objective":goal,"paths":checked})
    return specs

class Writer(AgentRun):
    def __init__(self,checkout,goal,instructions,paths,limit):
        super().__init__(checkout,goal,instructions,limit)
        self.paths=tuple(paths)
        self.fresh_read_from=0
    def prompt(self):
        messages=super().prompt()
        messages[0]["content"]+=(
            "\nISOLATED WRITER: only these actions are allowed: "+", ".join(sorted(ALLOWED))+
            ". Edits/patches require separate human approval and may target only these exact relative files: "+
            json.dumps(self.paths,ensure_ascii=False)+
            ". Never use MCP, web, builds, tests, shell, Git operations or shared source writes. "
            "Syntax checks are not tests. Report evidence and unfinished work; no integration.")
        return messages
    def execute(self,obj):
        if not isinstance(obj,dict) or obj.get("action") not in ALLOWED:
            raise ValueError("Action unavailable in isolated writer mode.")
        if obj["action"] in {"edit","patch"} and obj.get("path") not in self.paths:
            raise ValueError("File is outside this writer's assigned paths.")
        if obj["action"]=="patch" and not any(e["action"] in {"read","read_lines"} and e["detail"]==obj.get("path") for e in self.events[self.fresh_read_from:]):
            raise ValueError("Read the target in this session before patching.")
        return super().execute(obj)
    def decide(self,decision,allow):
        if not self.pending or self.pending["kind"]!="edit" or self.pending["detail"] not in self.paths:
            raise ValueError("No assigned-file edit to approve.")
        return super().decide(decision,allow)

def changed_paths(checkout):
    raw=w.git(checkout,"status","--porcelain=v1","-z","--untracked-files=all",
              "--ignored=matching","--ignore-submodules=none","--no-renames")[0]
    paths=[]
    for item in raw.split("\0"):
        if not item:continue
        if len(item)<4 or item[2]!=" ":raise ValueError("Unexpected Git status format.")
        paths.append(item[3:])
    return paths

class WritingTeam(Team):
    def __init__(self,root,area,objective,specs,mode,limit):
        super().__init__(root,objective,"",len(specs),mode)
        self.area=area
        self.base=w.head(root)
        self.spaces={}
        self.journal=None
        self.revision=None
        self.state="running"
        # Explicit human tasks, no model-generated paths or permissions.
        for spec in specs:
            if w.head(root)!=self.base:raise ValueError("Source HEAD advanced; review retained worktrees.")
            record=w.create(root,area,True)
            checkout=Path(record["checkout"])
            self.spaces[spec["role"]]=record
            if record["base"]!=self.base:raise ValueError("Different base; review retained worktrees.")
            instructions=compat.context(checkout)
            if len(instructions)>6500:raise ValueError("Project instructions exceed writer budget.")
            writer=Writer(checkout,"Parent objective: "+objective+"\nAssigned task: "+spec["objective"],
                          instructions,spec["paths"],limit)
            self.workers.append((spec["role"],spec["objective"],writer))
    def checkpoint(self):
        rows=[]
        for role,goal,run in self.workers:
            checkout=self.verify(role,run)
            rows.append({"role":role,"objective":goal,"paths":list(run.paths),
                         "worktree_id":self.spaces[role]["id"],"state":run.state,
                         "limit":run.limit,"steps":run.steps,"plan":list(run.plan),
                         "events":[{k:e[k] for k in ("step","action","detail")} for e in run.events],
                         "summary":run.summary,"instructions_sha256":digest(compat.context(checkout)),
                         "files":content_state(checkout,run.paths)})
        return {"schema":1,"base":self.base,"objective":self.objective,"mode":self.mode,
                "state":self.state,"rounds":self.rounds,"summary":self.summary,
                "metrics":dict(self.metrics),"degraded":self.degraded,"workers":rows}
    def enable_journal(self,journal):
        self.revision=journal.create(self.id,self.project,self.checkpoint())
        self.journal=journal
    def begin_journal(self,phase):
        if self.journal is not None:
            self.revision=self.journal.begin(self.id,self.project,self.revision,phase)
    def finish_journal(self,phase):
        if self.journal is not None:
            self.revision=self.journal.finish(self.id,self.project,self.revision,phase,self.checkpoint())
    @classmethod
    def restore(cls,root,area,journal,record):
        p=record["payload"]
        if record["phase"]!="stable" or p.get("schema")!=1 or p["state"]!="running":
            raise ValueError("Only a stable active checkpoint is resumable. Interrupted operations need manual review.")
        if w.head(root)!=p["base"] or w.status(root):raise ValueError("Original source changed; recovery blocked.")
        specs=task_specs(root,[{k:r[k] for k in ("role","objective","paths")} for r in p["workers"]])
        team=cls.__new__(cls)
        Team.__init__(team,root,text_value(p["objective"],1800,"objective"),"",len(specs),p["mode"])
        team.id=record["id"];team.area=area;team.base=p["base"];team.spaces={}
        team.journal=journal;team.revision=record["revision"];team.state="running"
        team.rounds=p["rounds"];team.summary=p["summary"];team.metrics.update(p["metrics"])
        team.degraded=p["degraded"]
        ids=set()
        for spec,row in zip(specs,p["workers"]):
            if row["worktree_id"] in ids:raise ValueError("Duplicate worktree in checkpoint.")
            ids.add(row["worktree_id"])
            _,_,checkout,space=w.locate(root,area,row["worktree_id"])
            instructions=compat.context(checkout)
            if space["base"]!=team.base or digest(instructions)!=row["instructions_sha256"]:
                raise ValueError("Worktree base or instructions changed; recovery blocked.")
            if content_state(checkout,spec["paths"])!=row["files"]:
                raise ValueError("Assigned file contents changed; recovery blocked.")
            if not 2<=row["limit"]<=48 or not 0<=row["steps"]<=row["limit"] or row["state"] not in FINAL|{"ready","approval"}:
                raise ValueError("Invalid saved worker state.")
            run=Writer(checkout,"Parent objective: "+team.objective+"\nAssigned task: "+spec["objective"],
                       instructions,spec["paths"],row["limit"])
            run.steps=row["steps"];run.plan=list(row["plan"]);run.events=list(row["events"])
            run.summary=row["summary"];run.state=row["state"]
            run.fresh_read_from=len(run.events)
            if run.state=="approval":
                run.state="ready" if run.steps<run.limit else "limit"
                run.summary="Previous unapproved proposal discarded on recovery."
            run.event("recovery","Restored completed boundary; fresh reads and approvals required.",
                      {"assigned_paths":list(run.paths),"previous_state":row["state"],
                       "notice":"Historical observations, scopes, loaded skill and inference cache were not restored. Re-read necessary files."})
            team.spaces[spec["role"]]=space
            team.workers.append((spec["role"],spec["objective"],run))
            team.verify(spec["role"],run)
        team.finalize()
        # Claim the saved revision only after validation. A stale live instance cannot
        # subsequently begin an operation using its old journal revision.
        team.begin_journal("resume")
        team.finish_journal("resume")
        return team
    def verify(self,role,run,check_source=True):
        record=self.spaces[role]
        root,_,checkout,current=w.locate(self.project,self.area,record["id"])
        if checkout!=run.project or current["base"]!=self.base:
            raise ValueError("Worktree identity changed.")
        if check_source and (w.head(root)!=self.base or w.status(root)):
            raise ValueError("Original source changed; stop and review the retained worktrees.")
        unexpected=sorted(set(changed_paths(checkout))-set(run.paths))
        if unexpected:raise ValueError("Unexpected worktree changes: "+", ".join(unexpected)[:1000])
        return checkout
    def view(self):
        view=super().view()
        view["kind"]="isolated_writers"
        view["persistent"]=self.journal is not None
        view["source_base"]=self.base
        for row,(role,_,run) in zip(view["workers"],self.workers):
            row["worktree_id"]=self.spaces[role]["id"]
            row["assigned_paths"]=list(run.paths)
        view["note"]="Review-only result. Worktrees are retained; no merge or automatic cleanup."
        return view
    def finalize(self):
        if self.state not in {"failed","cancelled"} and all(run.state in FINAL for _,_,run in self.workers):
            self.state="finished" if all(run.state=="finished" for _,_,run in self.workers) else "incomplete"
            self.summary="Review isolated worktrees before any integration. No build/test or merge was performed."
    def round(self,invoke,configured,ram=None):
        with self.lock:
            if self.state!="running":raise ValueError("Writer team is not active.")
            ready=[(role,run) for role,_,run in self.workers if run.state=="ready"]
            if not ready:raise ValueError("Resolve pending approvals before continuing.")
            for role,run in ready:self.verify(role,run)
            self.begin_journal("round")
            super().round(invoke,configured,ram)
            self.finalize()
            self.finish_journal("round")
            return self.view()
    def decide(self,worker,decision,allow):
        with self.lock:
            if self.state!="running" or type(allow) is not bool:raise ValueError("Invalid team approval.")
            for role,_,run in self.workers:
                if run.id==worker:
                    if run.state!="approval" or not run.pending or run.pending["public"]["decision"]!=decision:
                        raise ValueError("Invalid or consumed worker approval.")
                    if allow:self.verify(role,run)
                    self.begin_journal("decision")
                    run.decide(decision,allow)
                    self.finalize()
                    self.finish_journal("decision")
                    return self.view()
            raise ValueError("Unknown writer.")
    def review(self):
        with self.lock:
            if self.state not in TERMINAL:raise ValueError("Finish or cancel the team before reviewing.")
            rows=[]
            for role,_,run in self.workers:
                record=self.spaces[role]
                try:
                    detail=w.inspect(self.project,self.area,record["id"])
                    checkout=Path(detail["checkout"])
                    actual=changed_paths(checkout)
                    rows.append({"role":role,"assigned_paths":list(run.paths),"changed_paths":actual,
                                 "unexpected_paths":sorted(set(actual)-set(run.paths)),**detail})
                except (ValueError,OSError) as exc:
                    rows.append({"role":role,"worktree_id":record["id"],"error":str(exc)})
            owners={}
            for row in rows:
                for path in row.get("changed_paths",[]):
                    owners.setdefault(path.casefold(),[]).append(row["role"])
            conflicts=[{"path":path,"roles":roles} for path,roles in sorted(owners.items()) if len(set(roles))>1]
            return {"id":self.id,"state":self.state,"source_base":self.base,"worktrees":rows,
                    "same_path_conflicts":conflicts,
                    "review_required":True,"integrated":False,
                    "note":"Same-path checks only; semantic conflicts, untracked content and test results require independent review."}
    def cancel(self):
        with self.lock:
            if self.state in TERMINAL:return self.view()
            self.begin_journal("cancel")
            super().cancel()
            self.finish_journal("cancel")
            return self.view()

class WritingTeams:
    def __init__(self):
        self.items={}
        self.lock=threading.Lock()
    def start(self,root,data,objective,tasks,mode="auto",limit=12,approved=False,persist=False):
        if approved is not True:raise ValueError("Explicit worktree creation consent required.")
        if type(persist) is not bool:raise ValueError("Persistence consent must be boolean.")
        if mode not in {"auto","sequential"} or type(limit) is not int or not 2<=limit<=48:
            raise ValueError("Invalid writer team mode or step limit.")
        objective=text_value(objective,1800,"team objective")
        root=w.validate_repo(root)
        specs=task_specs(root,tasks)
        data=w.directory(data)
        area=data/"agent-worktrees"
        if area==root or area.is_relative_to(root) or root.is_relative_to(area):
            raise ValueError("Worktree area must be outside and separate from selected project.")
        with self.lock:
            if any(team.state not in TERMINAL for team in self.items.values()):
                raise ValueError("Finish or cancel the active writing team first.")
            if len(self.items)>=3:self.items.pop(next(iter(self.items)))
            area.mkdir(exist_ok=True)
            area=w.workspace(root,area)
            try:
                team=WritingTeam(root,area,objective,specs,mode,limit)
                if persist:team.enable_journal(Journal(data))
            except (ValueError,OSError) as exc:
                raise ValueError(str(exc)+"; any created worktrees are retained in "+str(area)) from exc
            self.items[team.id]=team
            return team.view()
    def resume(self,root,data,ident,approved=False):
        if approved is not True:raise ValueError("Explicit local recovery consent required.")
        root=w.validate_repo(root);data=w.directory(data)
        area=w.workspace(root,data/"agent-worktrees")
        with self.lock:
            if any(team.state not in TERMINAL for team in self.items.values()):
                raise ValueError("Finish the active writing team before recovering another.")
            journal=Journal(data)
            team=WritingTeam.restore(root,area,journal,journal.get(root,ident))
            if len(self.items)>=3:self.items.pop(next(iter(self.items)))
            self.items[team.id]=team
            return team.view()
    def checkpoints(self,root,data):
        return Journal(data).list(w.validate_repo(root))
    def delete_checkpoint(self,root,data,ident,approved=False):
        if approved is not True:raise ValueError("Explicit checkpoint deletion consent required.")
        with self.lock:
            if ident in self.items and self.items[ident].state not in TERMINAL:
                raise ValueError("Finish active team before deleting checkpoint.")
            return Journal(data).delete(w.validate_repo(root),ident)
    def get(self,ident):
        if not isinstance(ident,str):raise ValueError("Invalid writing team ID.")
        with self.lock:
            if ident not in self.items:raise ValueError("Unknown writing team; retained worktrees can be inspected with worktree_cli.")
            return self.items[ident]
