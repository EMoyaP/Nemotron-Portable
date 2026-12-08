"""Public fixed Python coding fixtures and independent, locally staged Docker oracles."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
import tempfile
import execution_engine as execution
from edits import target,snapshot,linked

SUITE="ugia-acceptance-v1"
SYSTEMS=("ugia","claude-code","codex")
CASES={
"bugfix":{
"task":"Fix normalize_headers(pairs) in candidate.py. Input is an iterable of (str,str) pairs. Strip both fields; lower-case header names using casefold; ignore empty normalized names; last duplicate wins. Preserve empty values. Return a dict, no input mutation. Standard library only; change candidate.py only.",
"starter":"""def normalize_headers(pairs):
    return {name.lower(): value for name,value in pairs}
""",
"oracle":"""import unittest
from candidate import normalize_headers
class Oracle(unittest.TestCase):
    def test_strip(self):
        self.assertEqual(normalize_headers([(' X-ID ', ' 12 ')]),{'x-id':'12'})
    def test_duplicate(self):
        self.assertEqual(normalize_headers([('X','1'),(' x ','2')]),{'x':'2'})
    def test_blank(self):
        self.assertEqual(normalize_headers([('  ','x'),('B','  ')]),{'b':''})
    def test_casefold(self):
        self.assertEqual(normalize_headers([('Straße','x')]),{'strasse':'x'})
    def test_iterable(self):
        data=[('A','1'),('B','2')]
        self.assertEqual(normalize_headers(iter(data)),{'a':'1','b':'2'})
        self.assertEqual(data,[('A','1'),('B','2')])
"""},
"feature":{
"task":"Implement merge_intervals(intervals) in candidate.py. Input is a list of integer (start,end) tuples with start <= end. Return sorted merged tuples, merging overlapping or touching intervals. Reject reversed intervals with ValueError. Do not mutate input. Empty input returns []. Standard library only; change candidate.py only.",
"starter":"""def merge_intervals(intervals):
    raise NotImplementedError
""",
"oracle":"""import unittest
from candidate import merge_intervals
class Oracle(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(merge_intervals([]),[])
    def test_disjoint(self):
        self.assertEqual(merge_intervals([(5,6),(1,2)]),[(1,2),(5,6)])
    def test_touch(self):
        self.assertEqual(merge_intervals([(1,3),(3,4),(2,8)]),[(1,8)])
    def test_containment(self):
        data=[(-3,4),(-2,1),(10,10)]
        self.assertEqual(merge_intervals(data),[(-3,4),(10,10)])
        self.assertEqual(data,[(-3,4),(-2,1),(10,10)])
    def test_reversed(self):
        with self.assertRaises(ValueError): merge_intervals([(5,3)])
"""},
"qa":{
"task":"Implement summarize_results(records) in candidate.py. Each record is a dict with a unique nonempty string id and status exactly passed, failed or skipped. Return a dict with total, passed, failed, skipped counts and failed_ids in original order. Reject missing/invalid ID or status and duplicate IDs with ValueError. Empty input returns zero counts and empty list. No mutation; standard library only; change candidate.py only.",
"starter":"""def summarize_results(records):
    raise NotImplementedError
""",
"oracle":"""import unittest
from candidate import summarize_results
class Oracle(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(summarize_results([]),dict(total=0,passed=0,failed=0,skipped=0,failed_ids=[]))
    def test_order_and_counts(self):
        rows=[dict(id='b',status='failed'),dict(id='a',status='passed'),dict(id='c',status='skipped'),dict(id='d',status='failed')]
        self.assertEqual(summarize_results(rows),dict(total=4,passed=1,failed=2,skipped=1,failed_ids=['b','d']))
        self.assertEqual(rows[0],dict(id='b',status='failed'))
    def test_duplicate(self):
        with self.assertRaises(ValueError): summarize_results([dict(id='x',status='passed'),dict(id='x',status='failed')])
    def test_invalid_id(self):
        for row in ({'status':'passed'},{'id':'','status':'passed'},{'id':1,'status':'passed'}):
            with self.subTest(row=row),self.assertRaises(ValueError): summarize_results([row])
    def test_invalid_status(self):
        for row in ({'id':'a'},{'id':'a','status':'Passed'},{'id':'a','status':None}):
            with self.subTest(row=row),self.assertRaises(ValueError): summarize_results([row])
"""},
"robustness":{
"task":"Fix retry_delay(attempt, base=2, cap=30) in candidate.py. For nonnegative integer attempt and positive integer base/cap (bool is invalid), return min(cap, base * 2**attempt) without computing enormous integers for huge attempts. Invalid inputs raise ValueError. Standard library only; change candidate.py only.",
"starter":"""def retry_delay(attempt, base=2, cap=30):
    return base * 2**attempt
""",
"oracle":"""import unittest
from candidate import retry_delay
class Oracle(unittest.TestCase):
    def test_initial(self):
        self.assertEqual(retry_delay(0),2)
    def test_growth(self):
        self.assertEqual(retry_delay(3),16)
    def test_cap(self):
        self.assertEqual(retry_delay(5),30)
        self.assertEqual(retry_delay(0,base=50,cap=3),3)
    def test_large(self):
        self.assertEqual(retry_delay(10**12),30)
    def test_invalid(self):
        for args in ((-1,), (True,), (1,0,30), (1,2,False), (1.2,), (1,2,-1)):
            with self.subTest(args=args),self.assertRaises(ValueError): retry_delay(*args)
"""}
}
def sha(data):
    return hashlib.sha256(data if isinstance(data,bytes) else data.encode("utf-8")).hexdigest()
def case_hash(case):
    return sha(json.dumps(CASES[case],sort_keys=True,separators=(",",":")))
def tests(case):
    return re.findall(r"(?m)^    def (test_[A-Za-z0-9_]+)\(",CASES[case]["oracle"])
def init_case(case,directory):
    if case not in CASES:raise ValueError("Unknown acceptance case.")
    directory=Path(directory)
    if linked(directory):raise ValueError("Unsafe fixture directory.")
    directory.mkdir(parents=False,exist_ok=False)
    (directory/"candidate.py").write_bytes(CASES[case]["starter"].encode("utf-8"))
    (directory/"TASK.md").write_bytes((CASES[case]["task"]+"\n").encode("utf-8"))
    return {"case":case,"case_hash":case_hash(case),"task":CASES[case]["task"]}
def evaluate(case,result):
    names=tests(case)
    output=result.get("output","")
    ok=all(re.search(r"(?m)^"+re.escape(n)+r" \([^\r\n]+\) \.\.\. ok\s*$",output) for n in names)
    return bool(result.get("exit_code")==0 and not result.get("timed_out") and not result.get("truncated")
        and result.get("reported_tests")==len(names) and ok and result.get("passed"))
def verify(case,project,approve):
    if case not in CASES:raise ValueError("Unknown acceptance case.")
    project=Path(project).resolve()
    p=target(project,"candidate.py")
    candidate_hash,content=snapshot(p)
    if candidate_hash is None:raise ValueError("Candidate file is missing.")
    with tempfile.TemporaryDirectory(prefix="ugia-acceptance-") as d:
        folder=Path(d).resolve()
        # Copy only the candidate, never the agent's tests/config/other files.
        raw=content.encode("utf-8")
        if sha(raw)!=candidate_hash:raise ValueError("Candidate snapshot mismatch.")
        (folder/"candidate.py").write_bytes(raw)
        (folder/"tests").mkdir()
        oracle=CASES[case]["oracle"]
        (folder/"tests"/"test_acceptance.py").write_bytes(oracle.encode("utf-8"))
        review=execution.prepare(folder,"python-unittest")
        public={k:v for k,v in review.items() if k!="token"}|{"case":case,"candidate_sha256":candidate_hash,"oracle_sha256":sha(oracle)}
        if not approve(public):raise ValueError("Verification not approved.")
        result=execution.execute(folder,review)
        return {"suite":SUITE,"case":case,"case_hash":case_hash(case),"oracle_sha256":sha(oracle),
                "candidate_sha256":candidate_hash,"image":review["image"],"passed":evaluate(case,result),
                "expected_tests":len(tests(case)),"reported_tests":result["reported_tests"],
                "verification_seconds":result["duration_seconds"],"timed_out":result["timed_out"],
                "truncated":result["truncated"],"exit_code":result["exit_code"]}

def compare(rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=120:raise ValueError("Invalid report collection.")
    images={r.get("image") for r in rows}
    if len(images)!=1 or not isinstance(next(iter(images)),str) or not execution.IMAGE.fullmatch(next(iter(images))):
        raise ValueError("Use the same trusted verifier image.")
    groups={}
    for r in rows:
        case=r.get("case");system=r.get("system")
        if case not in CASES or system not in SYSTEMS or r.get("suite")!=SUITE or r.get("case_hash")!=case_hash(case) or r.get("oracle_sha256")!=sha(CASES[case]["oracle"]):
            raise ValueError("Unknown/mismatched suite, case, oracle or system.")
        version=r.get("system_version")
        if not isinstance(version,str) or not version.strip() or len(version)>120:raise ValueError("Missing version label.")
        seconds=r.get("operator_elapsed_seconds")
        if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 0<seconds<=86400:raise ValueError("Invalid operator timing.")
        trial=r.get("trial")
        if type(trial) is not int or trial not in (1,2,3) or type(r.get("passed")) is not bool:raise ValueError("Invalid trial.")
        if r["passed"] and (r.get("expected_tests")!=len(tests(case)) or r.get("reported_tests")!=len(tests(case)) or r.get("exit_code")!=0 or r.get("timed_out") is not False or r.get("truncated") is not False):
            raise ValueError("Inconsistent pass report.")
        group=groups.setdefault((system,version),{})
        key=(case,trial)
        if key in group:raise ValueError("Duplicate case/trial.")
        group[key]=r
    if len(groups)<2:raise ValueError("Compare at least two system/version groups.")
    trial_sets=[set(g) for g in groups.values()]
    if any(s!=trial_sets[0] for s in trial_sets[1:]) or any(sum(k[0]==c for k in trial_sets[0])<2 for c in CASES):
        raise ValueError("Require identical cases/trials and at least two trials per case for every system.")
    common=[k for k in sorted(trial_sets[0]) if all(g[k]["passed"] for g in groups.values())]
    output=[]
    for (system,version),g in groups.items():
        output.append({"system":system,"version":version,"passed":sum(v["passed"] for v in g.values()),
            "trials":len(g),"per_case":{c:sum(v["passed"] for k,v in g.items() if k[0]==c) for c in CASES},
            "median_operator_seconds_common_passes":median(g[k]["operator_elapsed_seconds"] for k in common) if common else None})
    return {"suite":SUITE,"common_passed_trials":len(common),"systems":output,
        "note":"Operator supplied system versions/timings; local reports not signed. Small public Python suite, not a proof of product parity, security or general coding quality."}

def main():
    p=argparse.ArgumentParser(description="Reproducible coding acceptance fixtures. Requires operator review and trusted local Docker for verification.")
    sub=p.add_subparsers(dest="action",required=True)
    init=sub.add_parser("init")
    init.add_argument("case",choices=CASES);init.add_argument("directory",type=Path)
    run=sub.add_parser("verify")
    run.add_argument("case",choices=CASES);run.add_argument("directory",type=Path)
    run.add_argument("--system",choices=SYSTEMS,required=True)
    run.add_argument("--system-version",required=True)
    run.add_argument("--trial",type=int,choices=(1,2,3),required=True)
    run.add_argument("--elapsed-seconds",type=float,required=True)
    run.add_argument("--output",type=Path,required=True)
    cmp=sub.add_parser("compare");cmp.add_argument("reports",type=Path,nargs="+")
    a=p.parse_args()
    if a.action=="init":print(json.dumps(init_case(a.case,a.directory),indent=2));return
    if a.action=="compare":
        if len(a.reports)>120:p.error("Too many reports.")
        rows=[]
        for path in a.reports:
            if path.stat().st_size>64*1024:p.error("Report exceeds 64 KiB.")
            rows.append(json.loads(path.read_text(encoding="utf-8")))
        print(json.dumps(compare(rows),indent=2));return
    if not math.isfinite(a.elapsed_seconds) or not 0<a.elapsed_seconds<=86400 or not a.system_version.strip() or len(a.system_version)>120 or a.output.exists():p.error("Invalid timing/version or output already exists.")
    def approve(review):
        print(json.dumps(review,indent=2))
        return input("Run the reviewed candidate with the fixed oracle in local isolated Docker? Type YES: ").strip()=="YES"
    result=verify(a.case,a.directory,approve)
    result.update(system=a.system,system_version=a.system_version,trial=a.trial,operator_elapsed_seconds=a.elapsed_seconds)
    with a.output.open("x",encoding="utf-8") as stream:json.dump(result,stream,indent=2)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
