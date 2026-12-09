"""Opt-in Windows MoE calibration using the pinned MIT llama.cpp tuner."""
import argparse
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import time

ROOT=Path(__file__).resolve().parent

class MemoryStatus(ctypes.Structure):
    _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[
        (name,ctypes.c_ulonglong) for name in
        ("total","available","total_page","available_page","total_virtual","available_virtual","available_extended")]

def sample():
    if os.name!="nt":raise RuntimeError("Windows calibration only")
    m=MemoryStatus();m.length=ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise RuntimeError("RAM telemetry unavailable")
    smi=shutil.which("nvidia-smi")
    if not smi:raise RuntimeError("NVIDIA telemetry unavailable")
    result=subprocess.run([smi,"--query-gpu=memory.total,memory.used,memory.free,temperature.gpu,utilization.gpu",
        "--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=3,check=True)
    lines=result.stdout.strip().splitlines()
    if len(lines)!=1:raise RuntimeError("Exactly one NVIDIA GPU required")
    total,used,free,temp,util=(int(x.strip()) for x in lines[0].split(","))
    return {"timestamp":time.time(),"ram_total_gib":m.total/2**30,"ram_free_gib":m.available/2**30,
            "vram_total_mib":total,"vram_used_mib":used,"vram_free_mib":free,"gpu_c":temp,"gpu_util_percent":util}

def check_limits(s):
    if s["vram_total_mib"]<7800:raise RuntimeError("Insufficient total VRAM")
    if s["ram_free_gib"]<12:raise RuntimeError("Available RAM below 12 GiB")
    if s["vram_used_mib"]>=7000 or s["vram_free_mib"]<1150:raise RuntimeError("Experimental VRAM limit reached")
    if s["gpu_c"]>=80:raise RuntimeError("GPU temperature limit reached")

def port_open(port):
    with socket.socket() as sock:
        sock.settimeout(.5)
        return sock.connect_ex(("127.0.0.1",port))==0

def local_model(file):
    if not isinstance(file,str) or Path(file).name!=file or not file.lower().endswith(".gguf"):
        raise RuntimeError("Invalid configured model filename")
    p=ROOT/"models"/file
    if not p.is_file():raise RuntimeError("Configured local model file missing: "+file)
    return str(p)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gpu-layers",type=int,choices=(16,24,32),default=16)
    p.add_argument("--max-mib",type=int,choices=(1024,1536,2048,2560,3072),default=2048)
    p.add_argument("--load-mode",choices=("mmap","none"),default="mmap")
    p.add_argument("--confirm-supervised",action="store_true",required=True)
    a=p.parse_args()
    if os.name!="nt" or not a.confirm_supervised:raise SystemExit("Requires supervised Windows calibration")
    if port_open(8080) or port_open(8765):raise SystemExit("Close UGIA Studio and its local model first")
    cfg=json.loads((ROOT/"studio-config.json").read_text(encoding="utf-8-sig"))
    if cfg.get("runtime_tag")!="b12973" or cfg.get("runtime")!="cuda12":
        raise SystemExit("Pinned CUDA12 b12973 installation required")
    server=Path(cfg["server"])
    if not server.is_absolute():server=ROOT/server
    if not server.is_file() or server.name.lower()!="llama-server.exe":
        raise SystemExit("Configured llama-server.exe missing")
    selected=next(row for row in cfg["models"] if row["id"]=="qwen4")
    model=local_model(selected["file"])
    projector=local_model(cfg["projector"]["file"])
    files=[local_model(row["file"]) for row in cfg["shards"]]+[projector]
    if len(files)!=3 or model not in files:raise SystemExit("Expected two configured shards and projector")
    start=sample();check_limits(start)
    weight_gib=sum(Path(f).stat().st_size for f in files)/2**30
    if start["ram_free_gib"]<weight_gib+12 or start["vram_free_mib"]<6500:
        raise SystemExit("Insufficient startup memory headroom")
    out=ROOT/"data"/"moe-calibration"/(time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(4))
    out.mkdir(parents=True,exist_ok=False)
    def guard():
        s=sample()
        with (out/"telemetry.jsonl").open("a",encoding="utf-8") as f:f.write(json.dumps(s)+"\n")
        check_limits(s)
    spec=importlib.util.spec_from_file_location("ugia_pinned_moe_tuner",ROOT/"vendor"/"llama-moe-tune"/"moe_cache_tune.py")
    tuner=importlib.util.module_from_spec(spec);spec.loader.exec_module(tuner)
    for key in list(os.environ):
        if key.upper().startswith(("LLAMA_","UGIA_LLM_API_KEY","HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","HF_TOKEN","OPENAI_API_KEY")):
            os.environ.pop(key,None)
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    tuner.AUTH_KEY=secrets.token_hex(32)
    os.environ["LLAMA_API_KEY"]=tuner.AUTH_KEY
    tuner.SAMPLE_GUARD=guard
    tuner.MAX_REAL_MIB=a.max_mib
    cmd=[str(server),"-m",model,"--mmproj",projector,"--no-mmproj-offload","--cpu-moe",
         "-ngl",str(a.gpu_layers),"-c","16384","--parallel","1","--flash-attn","auto","--cache-ram","0",
         "-ctk","f16","-ctv","f16","--load-mode",a.load_mode,"--lazy-mode","auto","--spec-type","none"]
    print("Local calibration output:",out,flush=True)
    print("Supervise CPU temperatures/paging and stop on instability. No profile will be applied.",flush=True)
    guard()
    tuner.tune(cmd,str(out),a.max_mib)
    print("Validate the suggested parameters with exact text, image and agent tests before adoption.",flush=True)

if __name__=="__main__":main()
