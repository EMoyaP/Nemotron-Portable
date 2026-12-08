"""Read-only specialist teams, shared model, bounded adaptive admission.
No background workers survive a round; only explicitly requested rounds run.
"""
import ctypes
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import queue
import secrets
import threading
import time
from agent_runtime import AgentRun, Agents, FINAL, text_value, select_project
import claude_compat as compat
from code_intelligence import CodeIndex
from adaptive_engine import AdaptiveAdmission

GIB=1024**3
MAX_WORKERS=5
WORKER_STEPS=6
TEAM_TTL=3600

def free_ram():
    try:
        if hasattr(ctypes,"windll"):
            class Status(ctypes.Structure):
                _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[
                    (name,ctypes.c_ulonglong) for name in
                    ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]
            status=Status()
            status.length=ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.available)
        else:
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1])*1024
    except (OSError,ValueError,AttributeError):
        pass
    return None

def capacity(configured, mode, ram, degraded=False):
    if mode=="sequential" or degraded or ram is None or ram<6*GIB:
        return 1
    return max(1,min(2,configured))

class SlotPool:
    """Bound inference separately from tool work. Explicit slot ownership."""
    def __init__(self,count,invoke):
        self.invoke=invoke
        self.slots=queue.Queue()
        for i in range(count): self.slots.put(i)
        self.lock=threading.Lock()
        self.active=0
        self.peak=0
        self.calls=0
        self.seconds=0.0
        self.failed=0
        self.prompt_tokens=0
        self.completion_tokens=0
        self.usage_calls=0
    def __call__(self,messages):
        slot=self.slots.get()
        start=time.monotonic()
        with self.lock:
            self.active+=1
            self.peak=max(self.peak,self.active)
        try:
            value=self.invoke(messages,slot)
            if isinstance(value,tuple) and len(value)==2:
                content,usage=value
                if isinstance(usage,dict) and type(usage.get("prompt_tokens")) is int and type(usage.get("completion_tokens")) is int:
                    with self.lock:
                        self.prompt_tokens+=max(0,usage["prompt_tokens"])
                        self.completion_tokens+=max(0,usage["completion_tokens"])
                        self.usage_calls+=1
                return content
            return value
        except Exception:
            with self.lock:self.failed+=1
            raise
        finally:
            with self.lock:
                self.active-=1
                self.calls+=1
                self.seconds+=time.monotonic()-start
            self.slots.put(slot)

class Specialist(AgentRun):
    """No writing, launching MCP, shell or delegation from specialist contexts."""
    def prompt(self):
        messages=super().prompt()
        messages[0]["content"]+=(
            "\nREAD-ONLY SPECIALIST: allowed actions are plan, list, search, read, "
            "read_lines, repo_map, repo_query, repo_impact, skill_suggest, build_detect, syntax, scope, skills, load_skill, finish. No edits, builds, MCP, web or commands."
            "Report concise findings with file paths/line numbers and uncertainty.")
        return messages
    def execute(self,obj):
        if not isinstance(obj,dict) or obj.get("action") not in {
                "plan","list","search","read","read_lines","repo_map","repo_query","repo_impact","skill_suggest","build_detect","syntax","scope","skills","load_skill","finish"}:
            raise ValueError("Specialists have read-only tools.")
        return super().execute(obj)

class Team:
    def __init__(self,project,objective,instructions,count=3,mode="auto"):
        self.id=secrets.token_urlsafe(24)
        self.project=project
        self.objective=objective
        self.instructions=instructions
        self.count=count
        self.mode=mode
        self.state="planning"
        self.workers=[]
        self.summary=""
        self.rounds=0
        self.degraded=False
        self.admission=AdaptiveAdmission()
        self.shared_index=CodeIndex(project)
        self.metrics={"inference_calls":0,"peak_concurrent":0,"inference_seconds_sum":0.0,
                      "last_round_seconds":0.0,"last_limit":1,"failures":0,
                      "prompt_tokens":0,"completion_tokens":0,"usage_calls":0,"wall_seconds_sum":0.0}
        self.lock=threading.RLock()
        self.touched=time.monotonic()
    def view(self):
        return {"id":self.id,"state":self.state,"objective":self.objective,
                "mode":self.mode,"rounds":self.rounds,"summary":self.summary,
                "workers":[{"role":role,"objective":goal,**run.view()}
                           for role,goal,run in self.workers],
                "metrics":dict(self.metrics),"adaptive_policy":self.admission.status()}
    def plan(self,infer):
        messages=[{"role":"system","content":
            "You coordinate read-only coding and QA specialists. Split the objective into independent, "
            "non-overlapping investigation tasks. Return JSON with only tasks: an array of objects "
            "with role and objective strings. Exactly the requested number. No editing or executing."},
            {"role":"user","content":json.dumps({"objective":self.objective,
                "number":self.count,"project_instructions":self.instructions},ensure_ascii=False)}]
        obj=json.loads(infer(messages))
        tasks=obj.get("tasks") if isinstance(obj,dict) else None
        if not isinstance(tasks,list) or len(tasks)!=self.count:
            raise ValueError("Coordinator returned an invalid task count.")
        workers=[]
        for item in tasks:
            if not isinstance(item,dict) or set(item)!={"role","objective"}:
                raise ValueError("Invalid specialist definition.")
            role=text_value(item["role"],80,"role")
            goal=text_value(item["objective"],800,"specialist objective")
            if role.casefold() in {r.casefold() for r,_,_ in workers}:
                raise ValueError("Duplicate specialist roles.")
            combined="Parent objective: "+self.objective+"\nYour independent investigation: "+goal
            specialist=Specialist(self.project,combined,self.instructions,WORKER_STEPS)
            specialist.code_index=self.shared_index
            workers.append((role,goal,specialist))
        self.workers=workers
        self.state="running"
    def synthesize(self,infer):
        results=[{"role":role,"objective":goal,"state":r.state,"summary":r.summary[:1200],
                  "evidence":[e for e in r.events if e["action"] in {"read","read_lines","search","syntax","repo_map"}][-5:]}
                 for role,goal,r in self.workers]
        messages=[{"role":"system","content":"Synthesize these read-only investigation results. Return JSON with "
                   "only summary (Spanish text, max 5000 chars). Cite reported file paths and uncertainty; "
                   "do not claim changes, tests or tool execution not recorded. Flag incomplete specialists."},
                  {"role":"user","content":json.dumps({"objective":self.objective,"results":results},ensure_ascii=False)}]
        obj=json.loads(infer(messages))
        if not isinstance(obj,dict) or set(obj)!={"summary"}:raise ValueError("Invalid synthesis.")
        self.summary=text_value(obj["summary"],5000,"summary")
        self.state="finished"
    def round(self,invoke,configured,ram=None):
        with self.lock:
            self.touched=time.monotonic()
            if self.state not in {"planning","running","synthesis"}:
                raise ValueError("Team is not active.")
            start=time.monotonic()
            running=self.state=="running"
            ready_count=sum(run.state=="ready" for _,_,run in self.workers)
            cap=capacity(configured,self.mode,ram,self.degraded) if running else 1
            n=self.admission.choose(cap,ready_count) if running else 1
            pool=SlotPool(n,invoke)
            self.metrics["last_limit"]=n
            self.rounds+=1
            try:
                if self.state=="planning":
                    self.plan(pool)
                elif self.state=="synthesis":
                    self.synthesize(pool)
                else:
                    ready=[run for _,_,run in self.workers if run.state=="ready"]
                    # At most five logical workers; inference permits are independent
                    # from file reads/searches, which may overlap on CPU.
                    with ThreadPoolExecutor(max_workers=max(1,len(ready))) as executor:
                        futures=[executor.submit(run.step,pool) for run in ready]
                        for future in futures:future.result()
                    if all(run.state in FINAL for _,_,run in self.workers):
                        self.state="synthesis"
            except Exception:
                self.state="failed"
                self.summary="Coordinator or local runtime failed; inspect specialist records and server logs."
            finally:
                self.metrics["inference_calls"]+=pool.calls
                self.metrics["peak_concurrent"]=max(self.metrics["peak_concurrent"],pool.peak)
                self.metrics["inference_seconds_sum"]+=round(pool.seconds,3)
                self.metrics["last_round_seconds"]=round(time.monotonic()-start,3)
                self.metrics["failures"]+=pool.failed
                self.metrics["prompt_tokens"]+=pool.prompt_tokens
                self.metrics["completion_tokens"]+=pool.completion_tokens
                self.metrics["usage_calls"]+=pool.usage_calls
                self.metrics["wall_seconds_sum"]+=self.metrics["last_round_seconds"]
                if running and pool.usage_calls==pool.calls and not pool.failed and pool.calls>=2 and cap==2:
                    self.admission.observe(n,pool.calls,pool.prompt_tokens,pool.completion_tokens,time.monotonic()-start)
                if pool.failed:self.degraded=True
            return self.view()
    def cancel(self):
        with self.lock:
            for _,_,r in self.workers:r.cancel()
            if self.state not in {"finished","failed"}:
                self.state="cancelled"
                self.summary="Team stopped between rounds."
            return self.view()

class Teams:
    def __init__(self):
        self.items={}
        self.lock=threading.Lock()
    def start(self,root,project,objective,count=3,mode="auto",skill="",references=None):
        p=select_project(root,project)
        objective=text_value(objective,1800,"team objective")
        if type(count) is not int or not 2<=count<=MAX_WORKERS or mode not in {"auto","sequential"}:
            raise ValueError("Use 2–5 specialists and auto/sequential mode.")
        instructions=compat.context(p,skill,references)
        if len(instructions)>6500:raise ValueError("Team instructions exceed 6500 characters; narrow the skill.")
        team=Team(p,objective,instructions,count,mode)
        with self.lock:
            self.items={k:v for k,v in self.items.items() if time.monotonic()-v.touched<TEAM_TTL}
            if len(self.items)>=3:
                finished=[v for v in self.items.values() if v.state in {"finished","failed","cancelled"}]
                if not finished:raise ValueError("Too many active teams.")
                del self.items[min(finished,key=lambda v:v.touched).id]
            self.items[team.id]=team
        return team.view()
    def get(self,id):
        if not isinstance(id,str):raise ValueError("Invalid team ID.")
        with self.lock:
            team=self.items.get(id)
            if not team or time.monotonic()-team.touched>=TEAM_TTL:
                raise ValueError("Unknown or expired team.")
            return team
