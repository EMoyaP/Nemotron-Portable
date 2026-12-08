import struct
from pathlib import Path
import tempfile
import unittest
from gguf_probe import probe,HEADS

def u32(v):return struct.pack("<I",v)
def u64(v):return struct.pack("<Q",v)
def text(s):
    b=s.encode()
    return u64(len(b))+b

def fixture(path,heads=(),nextn=1,arch="qwen4exp"):
    meta=[("general.architecture",8,text(arch)),("qwen4exp.block_count",4,u32(4)),
          ("qwen4exp.nextn_predict_layers",4,u32(nextn)),
          ("tokenizer.ggml.tokens",9,u32(8)+u64(2)+text("a")+text("b"))]
    data=b"GGUF"+u32(3)+u64(len(heads))+u64(len(meta))
    for k,t,v in meta:data+=text(k)+u32(t)+v
    for name in heads:data+=text(name)+u32(1)+u64(8)+u32(0)+u64(0)
    path.write_bytes(data)
class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.a=Path(self.tmp.name)/"a.gguf"
        self.b=Path(self.tmp.name)/"b.gguf"
    def tearDown(self):self.tmp.cleanup()
    def test_candidate_across_shards(self):
        names=[f"blk.3.nextn.{k}.weight" for k in HEADS]
        fixture(self.a,names[:3]);fixture(self.b,names[3:])
        self.assertTrue(probe([self.a,self.b])["mtp_candidate"])
    def test_missing_heads(self):
        fixture(self.a,["blk.3.nextn.eh_proj.weight"])
        r=probe([self.a])
        self.assertFalse(r["mtp_candidate"])
        self.assertEqual(len(r["missing_required_names"]),5)
    def test_mismatch_and_duplicate(self):
        fixture(self.a,nextn=1);fixture(self.b,nextn=2)
        with self.assertRaises(ValueError):probe([self.a,self.b])
        with self.assertRaises(ValueError):probe([self.a,self.a])
    def test_invalid_truncated(self):
        self.a.write_bytes(b"GGUF"+u32(3)+u64(1)+u64(1))
        with self.assertRaises(ValueError):probe([self.a])
    def test_other_architecture(self):
        fixture(self.a,arch="other")
        self.assertFalse(probe([self.a])["mtp_candidate"])
if __name__=="__main__":unittest.main()
