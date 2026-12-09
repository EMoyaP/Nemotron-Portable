import unittest
from execution_log import capture,display_text,MAX_DISPLAY

class ExecutionLogTests(unittest.TestCase):
    def test_control_codes_not_rendered(self):
        value="ok\r\n\x1b]52;abc\x07\x1b[31m\u202efail\x00\t"
        result=display_text(value)
        self.assertEqual(result,"ok\n]52;abc[31mfail\t")
    def test_capture_is_readonly_final(self):
        r=capture("build",{"profile":"python-test","output":"passed","exit_code":0,"duration_seconds":1.2})
        self.assertEqual(r["source"],"approved_isolated_execution")
        self.assertFalse(r["live"])
        self.assertEqual(r["output"],"passed")
    def test_bound_and_failure(self):
        r=capture("test",{"output":"x"*(MAX_DISPLAY+1),"exit_code":7,"timed_out":True})
        self.assertEqual(len(r["output"]),MAX_DISPLAY)
        self.assertTrue(r["truncated"])
        self.assertTrue(r["timed_out"])
        self.assertEqual(r["exit_code"],7)
    def test_no_fabricated_execution(self):
        self.assertIsNone(capture("test",{"output":"not a result"}))
        with self.assertRaises(ValueError):capture("shell",{})
if __name__=="__main__":unittest.main()
