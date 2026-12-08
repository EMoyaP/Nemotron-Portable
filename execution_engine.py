"""Opt-in local Docker test execution. Never pulls images or invokes a host shell."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time

MAX_BYTES=16*1024*1024
MAX_FILES=800
MAX_OUTPUT=16000
EXECUTION_LOCK=threading.Lock()
IMAGE=re.compile(r"^(?:docker\.io/library/)?python@sha256:[0-9a-f]{64}$")
TESTS={"python-unittest":["python","-B","-m","unittest","discover","-s","tests","-v"]}

def configured_image():
    image=os.environ.get("UGIA_TEST_IMAGE","")
    return image if IMAGE.fullmatch(image) else ""

def manifest(project):
    from agent_runtime import list_files, safe_file
    entries=[]
    total=0
    for rel in list_files(project):
        p=safe_file(project,rel)
        data=p.read_bytes()
        total+=len(data)
        if len(entries)>=MAX_FILES or total>MAX_BYTES:
            raise ValueError("Test snapshot exceeds file/byte limits.")
        entries.append((rel,hashlib.sha256(data).hexdigest(),len(data)))
    if not any(rel.startswith("tests/") and rel.endswith(".py") for rel,_,_ in entries):
        raise ValueError("No eligible Python tests in tests/.")
    return entries

def manifest_digest(entries):
    return hashlib.sha256(json.dumps(entries,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def docker_base():
    exe=shutil.which("docker.exe" if os.name=="nt" else "docker")
    if not exe:raise ValueError("Docker CLI not installed; no host fallback.")
    endpoint="npipe:////./pipe/docker_engine" if os.name=="nt" else "unix:///var/run/docker.sock"
    return [str(Path(exe).resolve()),"--host",endpoint]

def docker_env():
    # Ignore ambient Docker contexts, proxy/TLS settings and secrets.
    allowed={"PATH","SYSTEMROOT","WINDIR","TEMP","TMP","HOME","USERPROFILE","APPDATA","LOCALAPPDATA","LANG","LC_ALL","PATHEXT","SYSTEMDRIVE","PROGRAMFILES","PROGRAMFILES(X86)"}
    return {k:v for k,v in os.environ.items() if k.upper() in allowed}

def command(base,image,name,folder,profile):
    if not IMAGE.fullmatch(image) or profile not in TESTS:raise ValueError("Unapproved test profile/image.")
    path=str(Path(folder).resolve())
    if any(c in path for c in (",","\r","\n",'"')):raise ValueError("Unsupported snapshot path.")
    return base+["run","--name",name,"--pull","never","--network","none","--read-only",
        "--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","128",
        "--memory","1024m","--memory-swap","1024m","--cpus","2","--user","65534:65534",
        "--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=64m","--mount",
        "type=bind,source="+path+",target=/workspace,readonly","--workdir","/workspace",
        "--env","HOME=/tmp","--env","PYTHONDONTWRITEBYTECODE=1","--entrypoint","python",
        image]+TESTS[profile][1:]

def run_bounded(argv,timeout,env):
    p=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                       shell=False,env=env)
    output=bytearray()
    truncated=False
    def read():
        nonlocal truncated
        while True:
            chunk=p.stdout.read(4096)
            if not chunk:break
            space=MAX_OUTPUT-len(output)
            if len(chunk)>space:truncated=True
            if space>0:output.extend(chunk[:space])
    reader=threading.Thread(target=read,daemon=True)
    reader.start()
    expired=False
    try:p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        expired=True
        p.kill()
        p.wait(timeout=10)
    finally:
        reader.join(timeout=3)
        if not reader.is_alive():p.stdout.close()
    return {"exit_code":p.returncode,"timed_out":expired,"output":output.decode("utf-8","replace"),
            "truncated":truncated or reader.is_alive()}

def reported_test_count(output):
    matches=re.findall(r"(?m)^Ran (\d+) tests? in [0-9.]+s\s*$",output)
    return int(matches[-1]) if matches else 0

def prepare(project,profile):
    image=configured_image()
    if not image:raise ValueError("Set UGIA_TEST_IMAGE to a locally installed, approved Python image digest.")
    if profile not in TESTS:raise ValueError("Unsupported test profile.")
    docker_base()
    entries=manifest(project)
    return {"token":secrets.token_urlsafe(24),"profile":profile,"image":image,
        "digest":manifest_digest(entries),"files":[rel for rel,_,_ in entries],
        "file_count":len(entries),"bytes":sum(n for _,_,n in entries),
        "command":TESTS[profile],"warning":"Runs arbitrary project test code inside a local Linux Docker container, with network disabled, read-only snapshot, no host credentials or Docker socket. Snapshot files may contain secrets; review all paths. Requires trusted Docker engine/image; not a VM-grade guarantee. No host fallback."}

def execute(project,review):
    if not EXECUTION_LOCK.acquire(blocking=False):raise ValueError("Another isolated build or test is running.")
    try:return _execute(project,review)
    finally:EXECUTION_LOCK.release()

def _execute(project,review):
    from agent_runtime import safe_file
    if configured_image()!=review["image"]:raise ValueError("Approved image changed; request another review.")
    entries=manifest(project)
    if manifest_digest(entries)!=review["digest"]:raise ValueError("Project changed since approval; review again.")
    base=docker_base()
    env=docker_env()
    # Probe the exact local endpoint, not a user-selected remote Docker context.
    info=run_bounded(base+["info","--format","{{.OSType}}"],15,env)
    if info["exit_code"]!=0 or info["output"].strip()!="linux":
        raise ValueError("Local Linux Docker engine unavailable; no host fallback.")
    name="ugia-test-"+secrets.token_hex(12)
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="ugia-test-") as directory:
        folder=Path(directory)
        # mkdtemp is 0700 on Unix; allow read-only non-root container traversal.
        if os.name!="nt":folder.chmod(0o755)
        for rel,digest,_ in entries:
            data=safe_file(project,rel).read_bytes()
            if hashlib.sha256(data).hexdigest()!=digest:raise ValueError("Snapshot changed while copying.")
            dest=folder/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
            if os.name!="nt":dest.chmod(0o644)
        result=None
        cleanup=None
        try:
            result=run_bounded(command(base,review["image"],name,folder,review["profile"]),120,env)
        finally:
            # Remove by unique name even if client exits or times out.
            cleanup=run_bounded(base+["rm","-f","-v",name],20,env)
        if cleanup.get("timed_out") or (cleanup["exit_code"]!=0 and "No such container" not in cleanup["output"]):
            raise ValueError("Container cleanup not confirmed; inspect local Docker before retrying: "+name)
        result.update({"profile":review["profile"],"snapshot_digest":review["digest"],
                       "file_count":len(entries),"duration_seconds":round(time.monotonic()-start,3),
                       "reported_tests":reported_test_count(result["output"]),
                       "passed":result["exit_code"]==0 and not result["timed_out"] and reported_test_count(result["output"])>0})
        return result
