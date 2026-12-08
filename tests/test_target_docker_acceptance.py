import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import target_docker_acceptance as t

ID="sha256:"+"a"*64
PY="python@"+ID
DOCKER=(["docker"],{},{"os_type":"linux","kernel_version":"test","server_version":"test"})
def response(output,code=0):
    return {"output":output,"exit_code":code,"timed_out":False,"truncated":False}

class TargetAcceptanceTests(unittest.TestCase):
    def test_partial_success_not_full(self):
        with patch.object(t,"preflight",return_value=DOCKER),patch.object(t.b,"image_for",return_value=PY),patch.object(t.e,"configured_image",return_value=PY),patch.object(t.e,"run_bounded",return_value=response(ID)),patch.object(t.smoke,"run",return_value=[{"exit_code":0}]):
            report=t.assess(("python",))
        self.assertTrue(report["selected_passed"])
        self.assertFalse(report["full_matrix_passed"])
        self.assertFalse(report["windows_full_matrix_passed"])
    def test_missing_image_never_runs(self):
        with patch.object(t,"preflight",return_value=DOCKER),patch.object(t.b,"image_for",return_value=""),patch.object(t.smoke,"run") as run:
            report=t.assess(("node",))
        self.assertEqual(report["families"][0]["status"],"blocked")
        self.assertFalse(report["selected_passed"])
        run.assert_not_called()
    def test_missing_lock_never_runs(self):
        with patch.object(t,"preflight",return_value=DOCKER),patch.object(t.b,"image_for",return_value=ID),patch.object(t.smoke,"run") as run:
            report=t.assess(("dotnet",))
        self.assertEqual(report["families"][0]["status"],"blocked")
        run.assert_not_called()
    def test_wrong_local_id_never_runs(self):
        with patch.object(t,"preflight",return_value=DOCKER),patch.object(t.b,"image_for",return_value=ID),patch.object(t.e,"run_bounded",return_value=response("sha256:"+"b"*64)),patch.object(t.smoke,"run") as run:
            report=t.assess(("node",))
        self.assertEqual(report["families"][0]["status"],"blocked")
        run.assert_not_called()
    def test_preflight_failure_reports_all_blocked(self):
        with patch.object(t,"preflight",side_effect=ValueError("not available")),patch.object(t.smoke,"run") as run:
            report=t.assess(("python","node"))
        self.assertFalse(report["selected_passed"])
        self.assertEqual([x["status"] for x in report["families"]],["blocked","blocked"])
        run.assert_not_called()
    def test_failure_does_not_hide_remaining(self):
        with patch.object(t,"preflight",return_value=DOCKER),patch.object(t.b,"image_for",return_value=ID),patch.object(t.e,"run_bounded",return_value=response(ID)),patch.object(t.smoke,"run",side_effect=[AssertionError("bad test"),[{"exit_code":0}]]):
            report=t.assess(("node","go"))
        self.assertEqual([x["status"] for x in report["families"]],["failed","passed"])
        self.assertFalse(report["selected_passed"])
    def test_full_windows_matrix_only(self):
        with tempfile.TemporaryDirectory() as d:
            lock=Path(d)/"lock.json"
            lock.write_text("{}")
            with patch.object(t,"preflight",return_value=DOCKER),patch.object(t.platform,"system",return_value="Windows"),patch.object(t.b,"image_for",return_value=PY),patch.object(t.e,"configured_image",return_value=PY),patch.object(t.e,"run_bounded",return_value=response(ID)),patch.object(t.smoke,"run",return_value=[{"exit_code":0}]):
                report=t.assess(t.FAMILIES,lock)
        self.assertTrue(report["windows_full_matrix_passed"])
    def test_windows_container_rejected(self):
        with patch.object(t.e,"docker_base",return_value=["docker"]),patch.object(t.e,"run_bounded",return_value=response("windows|kernel|version")):
            with self.assertRaises(ValueError):t.preflight()
    def test_duplicate_family_rejected(self):
        with self.assertRaises(ValueError):t.assess(("node","node"))

if __name__=="__main__":
    unittest.main()
