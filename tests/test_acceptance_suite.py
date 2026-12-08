import io
from pathlib import Path
import tempfile
from types import ModuleType
import unittest
from unittest.mock import patch
import sys
import acceptance_suite as a
REFERENCES={
"bugfix":"""def normalize_headers(pairs):
    result={}
    for name,value in pairs:
        name=name.strip().casefold()
        if name:result[name]=value.strip()
    return result
""",
"feature":"""def merge_intervals(intervals):
    result=[]
    for start,end in sorted(intervals):
        if start>end:raise ValueError
        if result and start<=result[-1][1]:result[-1]=(result[-1][0],max(result[-1][1],end))
        else:result.append((start,end))
    return result
""",
"qa":"""def summarize_results(records):
    result=dict(total=0,passed=0,failed=0,skipped=0,failed_ids=[])
    seen=set()
    for row in records:
        i,s=row.get('id'),row.get('status')
        if not isinstance(i,str) or not i or i in seen or s not in ('passed','failed','skipped'):raise ValueError
        seen.add(i);result['total']+=1;result[s]+=1
        if s=='failed':result['failed_ids'].append(i)
    return result
""",
"robustness":"""def retry_delay(attempt,base=2,cap=30):
    if any(type(x) is not int for x in (attempt,base,cap)) or attempt<0 or min(base,cap)<=0:raise ValueError
    if attempt>=cap.bit_length():return cap
    return min(cap,base<<attempt)
"""
}
class AcceptanceTests(unittest.TestCase):
    def test_oracles_known_reference(self):
        for case,code in REFERENCES.items():
            candidate=ModuleType("candidate")
            # Only known, first-party reference code is executed here.
            exec(code,candidate.__dict__)
            module=ModuleType("test_acceptance")
            with patch.dict(sys.modules,{"candidate":candidate}):
                exec(a.CASES[case]["oracle"],module.__dict__)
                suite=unittest.defaultTestLoader.loadTestsFromModule(module)
                output=io.StringIO()
                result=unittest.TextTestRunner(stream=output,verbosity=2).run(suite)
            self.assertTrue(result.wasSuccessful(),output.getvalue())
            self.assertEqual(result.testsRun,len(a.tests(case)))
    def fake_result(self,case):
        return {"exit_code":0,"timed_out":False,"truncated":False,"reported_tests":len(a.tests(case)),
            "passed":True,"duration_seconds":1,
            "output":"\n".join(n+" (test_acceptance.Oracle."+n+") ... ok" for n in a.tests(case))}
    def test_oracle_result_strict(self):
        r=self.fake_result("bugfix")
        self.assertTrue(a.evaluate("bugfix",r))
        self.assertFalse(a.evaluate("bugfix",{**r,"reported_tests":0}))
        self.assertFalse(a.evaluate("bugfix",{**r,"truncated":True}))
        self.assertFalse(a.evaluate("bugfix",{**r,"output":"OK"}))
    def test_init_and_verify_staging(self):
        with tempfile.TemporaryDirectory() as d:
            project=Path(d)/"case"
            a.init_case("bugfix",project)
            (project/"ignored.py").write_text("never copy")
            def prepare(folder,profile):
                self.assertEqual(sorted(p.name for p in folder.iterdir()),["candidate.py","tests"])
                self.assertEqual((folder/"tests"/"test_acceptance.py").read_bytes(),a.CASES["bugfix"]["oracle"].encode("utf-8"))
                return {"image":"python@sha256:"+"a"*64,"token":"t"}
            with patch.object(a.execution,"prepare",side_effect=prepare),patch.object(a.execution,"execute",return_value=self.fake_result("bugfix")) as run:
                with self.assertRaises(ValueError):a.verify("bugfix",project,lambda _:False)
                run.assert_not_called()
                self.assertTrue(a.verify("bugfix",project,lambda _:True)["passed"])
                run.assert_called_once()
    def reports(self):
        return [{"suite":a.SUITE,"case":case,"case_hash":a.case_hash(case),"oracle_sha256":a.sha(a.CASES[case]["oracle"]),
            "image":"python@sha256:"+"a"*64,"system":system,"system_version":"test","trial":trial,
            "passed":True,"expected_tests":5,"reported_tests":5,"exit_code":0,"timed_out":False,"truncated":False,
            "operator_elapsed_seconds":10} for system in ("ugia","codex") for case in a.CASES for trial in (1,2)]
    def test_compare_balanced(self):
        rows=self.reports()
        r=a.compare(rows)
        self.assertEqual(r["common_passed_trials"],8)
        self.assertEqual(r["systems"][0]["passed"],8)
        with self.assertRaises(ValueError):a.compare(rows[:-1])
    def test_compare_failure_retained(self):
        rows=self.reports();rows[0]["passed"]=False
        r=a.compare(rows)
        self.assertEqual(r["common_passed_trials"],7)
        self.assertEqual(r["systems"][0]["passed"],7)
if __name__=="__main__":unittest.main()
