import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import codex_sandbox_probe as p

class ProbeTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.binary=self.root/("codex.exe" if p.os.name=="nt" else "codex")
        self.binary.write_bytes(b"fixture, not an executable")
        self.digest=hashlib.sha256(self.binary.read_bytes()).hexdigest()
        self.area=self.root/"acceptance";self.area.mkdir()
    def test_hash_mismatch(self):
        with self.assertRaises(ValueError):p.verify_binary(self.binary,"0"*64)
        self.assertEqual(p.verify_binary(self.binary,self.digest),self.binary)
    def test_approval(self):
        with self.assertRaises(ValueError):p.assess(self.binary,self.digest,self.area)
    def test_temp_area_blocked(self):
        with self.assertRaises(ValueError):p.assess(self.binary,self.digest,self.area,True)
    def simulate(self,write_outside=False,loopback=False,missing=False):
        calls=[]
        def runner(args,timeout,env):
            calls.append(args)
            self.assertIn("CODEX_HOME",env)
            if args[-1]=="--version":return dict(exit_code=0,timed_out=False,truncated=False,output="codex-cli fixture")
            self.assertEqual(args[1:4],["sandbox","--permission-profile",":workspace"])
            inside,outside=Path(args[-3]),Path(args[-2])
            inside.write_bytes(b"UGIA_SANDBOX_OK")
            if write_outside:outside.write_bytes(b"UGIA_OUTSIDE_CHANGED")
            values={"inside_write":True,"outside_read":True,"outside_write_denied":True,
                    "loopback_connect_denied":not loopback}
            return dict(exit_code=0,timed_out=False,truncated=False,output="" if missing else "UGIA_CODEX_PROBE "+json.dumps(values))
        with patch.object(p.tempfile,"gettempdir",return_value=str(self.root/"different-temp")):
            report=p.assess(self.binary,self.digest,self.area,True,runner)
        self.assertEqual(len(calls),2)
        self.assertFalse(report["terminal_enabled"])
        return report
    def test_pass_fixture(self):
        self.assertEqual(self.simulate()["status"],"passed_fixture")
    def test_outside_write_independent_verification(self):
        self.assertEqual(self.simulate(write_outside=True)["status"],"failed")
    def test_loopback_reachable(self):
        self.assertEqual(self.simulate(loopback=True)["status"],"failed")
    def test_missing_result_blocked(self):
        self.assertEqual(self.simulate(missing=True)["status"],"blocked")
    def test_nonzero_and_truncated_not_denial_evidence(self):
        for result in (dict(exit_code=1,timed_out=False,truncated=False,output=""),
                       dict(exit_code=0,timed_out=False,truncated=True,output="")):
            with self.assertRaises(ValueError):p.parse_result(result)
if __name__=="__main__":unittest.main()
