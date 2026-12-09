import json
import unittest
from unittest.mock import patch
import calibration_engine as c

class CalibrationTests(unittest.TestCase):
    def records(self,seconds=1):
        return [{"suite":c.SUITE,"case":name,"passed":True,"seconds":seconds,
                 "model":"local","slot_context":8192,"logical_cpus":8,"architecture":"x86_64",
                 "profile":{"model_hashes":["a"],"runtime_tag":"b","cpu":["CPU"],"gpu":["GPU"]}}
                for name in c.CASES for _ in range(2)]
    def test_exact_response(self):
        for name in c.CASES:
            _,expected=c.workload(name)
            self.assertTrue(c.evaluate({"choices":[{"finish_reason":"stop","message":{"content":json.dumps(expected)}}]},expected))
            self.assertFalse(c.evaluate({"choices":[{"finish_reason":"length","message":{"content":json.dumps(expected)}}]},expected))
    def test_compare(self):
        self.assertEqual(c.compare([self.records(2),self.records(1)])["ranking"][0]["report_index"],1)
    def test_failure_disqualifies(self):
        rows=self.records()
        rows[0]["passed"]=False
        self.assertFalse(c.summarize(rows)["eligible"])
        with self.assertRaises(ValueError):c.compare([rows,self.records()])
    def test_mixed_profiles(self):
        rows=self.records()
        rows[-1]["slot_context"]=16384
        with self.assertRaises(ValueError):c.summarize(rows)
    def test_real_call_contract_mock(self):
        _,expected=c.workload("copy")
        calls=[]
        def api(path,payload=None,port=None):
            calls.append((path,payload))
            if path=="/v1/models":return {"data":[{"id":"local"}]}
            if path=="/slots":return [{"id":0,"n_ctx":8192}]
            return {"choices":[{"finish_reason":"stop","message":{"content":json.dumps(expected)}}]}
        erased=[]
        def erase():erased.append(True);return True
        with patch.object(c,"profile",return_value={"model_hashes":["a"]}):
            row=c.run_case("copy",api,8080,lambda *a:512,erase)
        self.assertTrue(row["passed"])
        self.assertEqual(len(erased),2)
        self.assertFalse(calls[-1][1]["cache_prompt"])
        self.assertIsNone(row["decode_tps"])
    def test_idle_slot_validation(self):
        idle={"id":0,"n_ctx":8192,"is_processing":False}
        self.assertEqual(c.idle_slots([idle]),8192)
        for slots in ([],[{"id":0,"n_ctx":8192}],[dict(idle,is_processing=True)],[idle,idle],[dict(idle,id=1)]):
            with self.assertRaises(ValueError):c.idle_slots(slots)
    def test_interactive_case_rechecks_idle_before_erase(self):
        count=0
        def api(path,payload=None,port=None):
            nonlocal count
            if path=="/v1/models":return {"data":[{"id":"local"}]}
            if path=="/slots":
                count+=1
                return [{"id":0,"n_ctx":8192,"is_processing":count>1}]
            raise AssertionError("Unexpected inference")
        erased=[]
        with self.assertRaises(ValueError):
            c.run_case("copy",api,8080,lambda *a:512,lambda:erased.append(True),model="local",require_idle=True)
        self.assertEqual(count,2)
        self.assertFalse(erased)
    def test_interactive_case_idle_and_cleanup(self):
        _,expected=c.workload("copy")
        calls=[]
        def api(path,payload=None,port=None):
            calls.append(path)
            if path=="/v1/models":return {"data":[{"id":"local"}]}
            if path=="/slots":return [{"id":0,"n_ctx":8192,"is_processing":False}]
            return {"choices":[{"finish_reason":"stop","message":{"content":json.dumps(expected)}}]}
        erased=[]
        def erase():erased.append(True);return True
        with patch.object(c,"profile",return_value=None):
            row=c.run_case("copy",api,8080,lambda *a:512,erase,model="local",require_idle=True)
        self.assertTrue(row["passed"])
        self.assertEqual(calls.count("/slots"),2)
        self.assertEqual(erased,[True,True])
    def test_invalid_case(self):
        with self.assertRaises(ValueError):c.workload("private project")
if __name__=="__main__":unittest.main()
