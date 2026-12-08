"""Bounded GGUF v3 LE header inspection; never loads tensor data or executes model code."""
import argparse
import json
from pathlib import Path
import struct
import sys

MAX_HEADER=64*1024*1024
MAX_STRINGS=1000000
MAX_KV=20000
MAX_TENSORS=100000
SIZES={0:1,1:1,2:2,3:2,4:4,5:4,6:4,7:1,10:8,11:8,12:8}
META={"general.architecture","qwen4exp.block_count","qwen4exp.nextn_predict_layers"}
HEADS=("eh_proj","enorm","hnorm","hc_head_norm","hc_head_down","hc_head_up")

class Reader:
    def __init__(self,stream,size):
        self.stream=stream
        self.limit=min(size,MAX_HEADER)
        self.strings=0
    def read(self,n):
        if n<0 or self.stream.tell()+n>self.limit:raise ValueError("GGUF header exceeds bound or is truncated.")
        raw=self.stream.read(n)
        if len(raw)!=n:raise ValueError("Truncated GGUF header.")
        return raw
    def skip(self,n):
        if n<0 or self.stream.tell()+n>self.limit:raise ValueError("GGUF header exceeds bound or is truncated.")
        self.stream.seek(n,1)
    def u32(self):return struct.unpack("<I",self.read(4))[0]
    def u64(self):return struct.unpack("<Q",self.read(8))[0]
    def string(self,keep=False):
        self.strings+=1
        if self.strings>MAX_STRINGS:raise ValueError("Too many GGUF strings.")
        n=self.u64()
        if keep:
            if n>4096:raise ValueError("GGUF selected string too long.")
            return self.read(n).decode("utf-8")
        self.skip(n)
    def value(self,typ,keep=False):
        if typ==8:return self.string(keep)
        if typ==9:
            child,n=self.u32(),self.u64()
            if keep or n>MAX_STRINGS:raise ValueError("Unsupported selected GGUF array.")
            if child==8:
                for _ in range(n):self.string()
            elif child in SIZES:self.skip(n*SIZES[child])
            else:raise ValueError("Unsupported GGUF array type.")
            return None
        if typ not in SIZES:raise ValueError("Unknown GGUF metadata type.")
        if not keep:self.skip(SIZES[typ]);return None
        if typ==4:return self.u32()
        if typ==10:return self.u64()
        raise ValueError("Unexpected selected GGUF scalar type.")

def inspect(path):
    path=Path(path)
    if not path.is_file() or path.suffix.lower()!=".gguf":raise ValueError("Expected local GGUF shard.")
    with path.open("rb") as stream:
        r=Reader(stream,path.stat().st_size)
        if r.read(4)!=b"GGUF" or r.u32()!=3:raise ValueError("Only little-endian GGUF v3 is supported by this probe.")
        tensors,kv=r.u64(),r.u64()
        if tensors>MAX_TENSORS or kv>MAX_KV:raise ValueError("GGUF header count exceeds limit.")
        meta={}
        for _ in range(kv):
            key=r.string(True);typ=r.u32()
            if key in META:
                if key in meta:raise ValueError("Duplicate selected GGUF metadata.")
                meta[key]=r.value(typ,True)
            else:r.value(typ)
        heads=set()
        for _ in range(tensors):
            name=r.string(True)
            dims=r.u32()
            if not 1<=dims<=4:raise ValueError("Invalid tensor dimension count.")
            r.skip(dims*8+4+8)
            if ".nextn." in name:heads.add(name)
        return meta,heads

def probe(paths):
    if not isinstance(paths,(list,tuple)) or not 1<=len(paths)<=4:raise ValueError("Provide 1–4 local model shards.")
    merged={}
    heads=set()
    seen=set()
    for path in paths:
        p=Path(path).resolve()
        if p in seen:raise ValueError("Duplicate model shard.")
        seen.add(p)
        meta,names=inspect(p)
        for k,v in meta.items():
            if k in merged and merged[k]!=v:raise ValueError("Inconsistent shard metadata.")
            merged[k]=v
        heads.update(names)
    arch=merged.get("general.architecture")
    layers=merged.get("qwen4exp.block_count")
    nextn=merged.get("qwen4exp.nextn_predict_layers")
    valid=arch=="qwen4exp" and type(layers) is int and type(nextn) is int and 0<nextn<=4 and nextn<layers<=512
    required={f"blk.{i}.nextn.{name}.weight" for i in range(layers-nextn,layers) for name in HEADS} if valid else set()
    missing=sorted(required-heads)
    return {"architecture":arch,"block_count":layers,"nextn_layers":nextn,"shards":len(paths),
            "head_tensor_count":len(heads),"missing_required_names":missing,
            "mtp_candidate":bool(valid and required and not missing),
            "note":"Header evidence only. No tensor integrity, shapes, backend, speed or model compatibility certification."}

def main():
    p=argparse.ArgumentParser(description="Inspect local GGUF headers without loading weights.")
    p.add_argument("--require-mtp",action="store_true")
    p.add_argument("shards",nargs="+",type=Path)
    a=p.parse_args()
    try:result=probe(a.shards)
    except (OSError,ValueError,UnicodeError) as e:
        print(json.dumps({"error":str(e),"mtp_candidate":False}));return 2
    print(json.dumps(result,indent=2))
    return 1 if a.require_mtp and not result["mtp_candidate"] else 0
if __name__=="__main__":sys.exit(main())
