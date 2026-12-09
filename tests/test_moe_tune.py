import unittest
from moe_tune import check_limits
class MoETuneTests(unittest.TestCase):
    def test_guard(self):
        baseline=dict(vram_total_mib=8151,ram_free_gib=20,vram_used_mib=6500,vram_free_mib=1600,gpu_c=72)
        check_limits(baseline)
        for key,value in (("ram_free_gib",11.99),("vram_used_mib",7000),("vram_free_mib",1149),("gpu_c",80),("vram_total_mib",7799)):
            with self.subTest(key=key):
                with self.assertRaises(RuntimeError):check_limits(dict(baseline,**{key:value}))
