import unittest
from performance_engine import Performance
class PerformanceTest(unittest.TestCase):
    def test_native_metrics_and_bounds(self):
        p=Performance()
        p.record("agent",{"usage":{"prompt_tokens":100,"completion_tokens":20,"prompt_tokens_details":{"cached_tokens":50}},
            "timings":{"predicted_per_second":10}},2,0.1)
        row=p.status()["by_kind"]["agent"]
        self.assertEqual(row["cached_tokens_mean"],50)
        self.assertEqual(row["decode_tokens_per_second_mean"],10)
        self.assertIsNone(row["prompt_tokens_per_second_mean"])
        for _ in range(70):p.record("team",{},1)
        self.assertEqual(p.status()["window"],64)
        self.assertNotIn("agent",p.status()["by_kind"])
    def test_missing_not_zero(self):
        p=Performance()
        p.record("agent",{},1)
        self.assertIsNone(p.status()["by_kind"]["agent"]["cached_tokens_mean"])
if __name__=="__main__":unittest.main()
