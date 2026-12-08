"""Reviewed offline multistack builds. Fixed container recipes; never host shell."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import tempfile
import threading
import time

from execution_engine import docker_base, docker_env, run_bounded, manifest_digest, EXECUTION_LOCK

MAX_FILES=800
MAX_BYTES=24*1024*1024
MAX_FILE=64*1024
MAX_SCAN=4000
# Repository digest or full local content-addressed image ID; operator sets each trusted image.
IMAGE=re.compile(r"^(?:[a-z0-9][a-z0-9._/-]{0,180}@)?sha256:[0-9a-f]{64}$")
LOCK=EXECUTION_LOCK
EXCLUDE_DIRS={"node_modules","venv","__pycache__","dist","build","vendor","target","obj","bin","credentials","secrets","coverage"}
# Recipes are static application code, never model-provided shell.
# /source is read-only. /work is a disposable, size-bounded tmpfs.
PRELUDE='umask 077\ncp -R /source/. /work/\ncd /work\n'
NPM='mkdir -p /work/.npm-cache\nif [ -d /opt/ugia/npm-cache ]; then cp -R /opt/ugia/npm-cache/. /work/.npm-cache/; fi\nnpm ci --offline --ignore-scripts --no-audit --no-fund --cache /work/.npm-cache\n'
GO='export GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local GOCACHE=/work/.go-cache GOMODCACHE=/work/.go-mod-cache GOTMPDIR=/work/.go-tmp\nmkdir -p "$GOMODCACHE" "$GOTMPDIR"\nif [ -d /opt/ugia/go-mod-cache ]; then cp -R /opt/ugia/go-mod-cache/. "$GOMODCACHE/"; fi\n'
CARGO='export CARGO_HOME=/work/.cargo CARGO_TARGET_DIR=/work/.cargo-target CARGO_NET_OFFLINE=true\nmkdir -p "$CARGO_HOME"\nif [ -d /opt/ugia/cargo-cache ]; then cp -R /opt/ugia/cargo-cache/. "$CARGO_HOME/"; fi\n'
MAVEN='mkdir -p /work/.m2\nif [ -d /opt/ugia/maven-repo ]; then cp -R /opt/ugia/maven-repo/. /work/.m2/; fi\n'
DOTNET='export DOTNET_CLI_HOME=/work/.dotnet DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 NUGET_PACKAGES=/work/.nuget\nmkdir -p /work/.empty-nuget-feed\nfeed=/opt/ugia/nuget-feed\nif [ ! -d "$feed" ]; then feed=/work/.empty-nuget-feed; fi\ndotnet restore --locked-mode --source "$feed" -p:NuGetAudit=false\n'
CMAKE='cmake -S . -B /work/out -DFETCHCONTENT_FULLY_DISCONNECTED=ON\ncmake --build /work/out --parallel 2\n'
PY='python -m venv /work/.venv\nif [ -f requirements.txt ]; then /work/.venv/bin/python -m pip --disable-pip-version-check install --no-index --only-binary=:all: --find-links=/opt/ugia/wheels --require-hashes -r requirements.txt; fi\n'
# family, type, required root files, script, dependency cache
PROFILES={
    "python-test":("PYTHON","test",(),PY+"/work/.venv/bin/python -B -m unittest discover -s tests -v","/opt/ugia/wheels"),
    "node-build":("NODE","build",("package.json","package-lock.json"),NPM+"npm run build","/opt/ugia/npm-cache"),
    "node-test":("NODE","test",("package.json","package-lock.json"),NPM+"npm test","/opt/ugia/npm-cache"),
    "go-build":("GO","build",("go.mod",),GO+"go build -mod=readonly ./...","/opt/ugia/go-mod-cache"),
    "go-test":("GO","test",("go.mod",),GO+"go test -mod=readonly -count=1 ./...","/opt/ugia/go-mod-cache"),
    "rust-build":("RUST","build",("Cargo.toml","Cargo.lock"),CARGO+"cargo build --offline --locked","/opt/ugia/cargo-cache"),
    "rust-test":("RUST","test",("Cargo.toml","Cargo.lock"),CARGO+"cargo test --offline --locked","/opt/ugia/cargo-cache"),
    "maven-build":("MAVEN","build",("pom.xml",),MAVEN+"mvn -o -B -Dmaven.repo.local=/work/.m2 -DskipTests package","/opt/ugia/maven-repo"),
    "maven-test":("MAVEN","test",("pom.xml",),MAVEN+"mvn -o -B -Dmaven.repo.local=/work/.m2 test","/opt/ugia/maven-repo"),
    "dotnet-build":("DOTNET","build",(),DOTNET+"dotnet build --no-restore","/opt/ugia/nuget-feed"),
    "dotnet-test":("DOTNET","test",(),DOTNET+"dotnet test --no-restore","/opt/ugia/nuget-feed"),
    "cmake-build":("CMAKE","build",("CMakeLists.txt",),CMAKE,"image-provided compiler/dependencies"),
    "cmake-test":("CMAKE","test",("CMakeLists.txt",),CMAKE+"ctest --test-dir /work/out --output-on-failure --no-tests=error","image-provided compiler/dependencies")
}
def image_for(family):
    value=os.environ.get("UGIA_BUILD_"+family+"_IMAGE","").strip()
    return value if IMAGE.fullmatch(value) else ""
def configured():
    return [p for p,v in PROFILES.items() if image_for(v[0])]
def snapshot_manifest(project):
    from agent_runtime import safe_file, SECRET, BLOCKED
    from edits import ALLOWED,KNOWN_TEXT_NAMES
    entries=[]
    skipped=0
    count=0
    total=0
    for current,dirs,names in os.walk(project,followlinks=False,onerror=lambda e: (_ for _ in ()).throw(e)):
        keep=[]
        for d in sorted(dirs):
            p=Path(current)/d
            if (d.startswith(".") or d.lower() in EXCLUDE_DIRS|BLOCKED or SECRET.search(d) or
                p.is_symlink() or getattr(p.stat(follow_symlinks=False),"st_file_attributes",0)&0x400):
                skipped+=1
            else:keep.append(d)
        dirs[:]=keep
        count+=len(names)+len(keep)
        if count>MAX_SCAN:raise ValueError("Build snapshot scan limit exceeded; select a smaller project.")
        for name in sorted(names):
            p=Path(current)/name
            if name.startswith(".") or SECRET.search(name) or (p.suffix.lower().lstrip(".") not in ALLOWED and name not in KNOWN_TEXT_NAMES):
                skipped+=1
                continue
            rel=p.relative_to(project).as_posix()
            try:p=safe_file(project,rel)
            except ValueError:
                skipped+=1
                continue
            if not p.is_file():raise ValueError("Unsupported source entry: "+rel)
            if p.stat().st_size>MAX_FILE:raise ValueError("Eligible source exceeds 64 KiB: "+rel)
            data=p.read_bytes()
            if len(data)>MAX_FILE:raise ValueError("Source size changed: "+rel)
            try:data.decode("utf-8")
            except UnicodeError:raise ValueError("Eligible source is not UTF-8: "+rel) from None
            if b"\x00" in data:raise ValueError("Binary source entry: "+rel)
            total+=len(data)
            if len(entries)>=MAX_FILES or total>MAX_BYTES:raise ValueError("Build snapshot exceeds 800 files or 24 MiB.")
            entries.append((rel,hashlib.sha256(data).hexdigest(),len(data)))
    return sorted(entries),skipped
def matching(profile,paths):
    family,kind,required,_,_=PROFILES[profile]
    missing=[p for p in required if p not in paths]
    if family=="PYTHON" and not any(p.startswith("tests/") and PurePosixPath(p).name.startswith("test") and p.endswith(".py") for p in paths):
        missing.append("tests/test*.py")
    if family=="DOTNET":
        # A single root project/solution is unambiguous. A solution may
        # reference nested projects. At least one lockfile is required.
        roots=[p for p in paths if "/" not in p and p.endswith((".csproj",".fsproj",".sln"))]
        solutions=[p for p in roots if p.endswith(".sln")]
        if len(solutions)!=1 and len(roots)!=1:missing.append("one root .sln or project")
        if not any(PurePosixPath(p).name=="packages.lock.json" for p in paths):missing.append("packages.lock.json")
    return missing
def detect(project):
    entries,skipped=snapshot_manifest(project)
    paths={p for p,_,_ in entries}
    hints=[]
    markers={"package.json":"Node.js","go.mod":"Go","Cargo.toml":"Rust","pom.xml":"Java/Maven","build.gradle":"Gradle","build.gradle.kts":"Gradle","CMakeLists.txt":"C/C++ CMake","requirements.txt":"Python","pyproject.toml":"Python","pubspec.yaml":"Dart/Flutter","composer.json":"PHP","Package.swift":"Swift","Gemfile":"Ruby"}
    for path in sorted(paths):
        if "/" not in path and path in markers:hints.append(markers[path])
    if any(p.endswith((".csproj",".fsproj",".sln")) for p in paths):hints.append(".NET")
    if any(p.endswith(".py") for p in paths):hints.append("Python")
    profiles=[]
    for p,(family,kind,*_) in PROFILES.items():
        missing=matching(p,paths)
        if not missing:
            profiles.append({"profile":p,"kind":kind,"image_configured":bool(image_for(family))})
    return {"technologies":sorted(set(hints)),"matching_profiles":profiles,
            "eligible_files":len(entries),"excluded_entries":skipped,
            "note":"Root manifest hints; configured is not installed or tested. Snapshot excludes hidden files, dependencies, binary/non-allowlisted files and generated directories."}
def prepare(project,profile):
    if not isinstance(profile,str) or profile not in PROFILES:raise ValueError("Unknown fixed build profile.")
    family,kind,_,script,cache=PROFILES[profile]
    image=image_for(family)
    if not image:raise ValueError("Configure UGIA_BUILD_"+family+"_IMAGE with a trusted local image digest.")
    docker_base()
    entries,skipped=snapshot_manifest(project)
    missing=matching(profile,{p for p,_,_ in entries})
    if missing:raise ValueError("Missing or ambiguous project inputs: "+", ".join(missing))
    return {"token":secrets.token_urlsafe(24),"profile":profile,"kind":kind,"image":image,
        "digest":manifest_digest(entries),"files":[p for p,_,_ in entries],"excluded_entries":skipped,
        "bytes":sum(n for _,_,n in entries),"script":PRELUDE+script,"dependency_source":cache,
        "warning":"Runs build/test code including project scripts/plugins inside an offline local Linux container. Review all source paths and trusted image; filenames do not detect secrets. Temporary build outputs are discarded; no host writes or automatic downloads. Container isolation is not a VM-grade guarantee."}
def command(base,image,name,folder,profile):
    if profile not in PROFILES or not IMAGE.fullmatch(image):raise ValueError("Invalid fixed build profile/image.")
    path=str(Path(folder).resolve())
    if any(c in path for c in (",","\r","\n",'"')):raise ValueError("Unsupported snapshot path.")
    return base+["run","--name",name,"--pull","never","--network","none","--read-only",
        "--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","192",
        "--memory","2048m","--memory-swap","2048m","--cpus","2","--user","65534:65534",
        "--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777",
        "--tmpfs","/work:rw,exec,nosuid,nodev,size=768m,uid=65534,gid=65534,mode=0700",
        "--mount","type=bind,source="+path+",target=/source,readonly",
        "--workdir","/work","--env","HOME=/work","--env","CI=1",
        "--entrypoint","/bin/sh",image,"-eu","-c",PRELUDE+PROFILES[profile][3]]
def execute(project,review):
    if not LOCK.acquire(blocking=False):raise ValueError("Another isolated build is running.")
    try:return _execute(project,review)
    finally:LOCK.release()
def _execute(project,review):
    from agent_runtime import safe_file
    profile=review["profile"]
    family,kind,_,script,_=PROFILES[profile]
    if image_for(family)!=review["image"] or review["script"]!=PRELUDE+script:
        raise ValueError("Approved build configuration changed; review again.")
    entries,skipped=snapshot_manifest(project)
    if manifest_digest(entries)!=review["digest"] or skipped!=review["excluded_entries"]:
        raise ValueError("Project snapshot changed; request new approval.")
    base=docker_base()
    env=docker_env()
    info=run_bounded(base+["info","--format","{{.OSType}}"],15,env)
    if info["exit_code"]!=0 or info["timed_out"] or info["output"].strip()!="linux":
        raise ValueError("Local Linux Docker engine unavailable; no host fallback.")
    inspection=run_bounded(base+["image","inspect","--format","{{.Id}}",review["image"]],15,env)
    if inspection["exit_code"]!=0 or inspection["timed_out"] or inspection.get("truncated"):
        raise ValueError("Approved image not available locally. No image pulled.")
    if review["image"].startswith("sha256:") and inspection["output"].strip()!=review["image"]:
        raise ValueError("Local image ID mismatch; no execution.")
    name="ugia-build-"+secrets.token_hex(12)
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="ugia-build-") as directory:
        folder=Path(directory)
        if os.name!="nt":folder.chmod(0o755)
        for rel,digest,_ in entries:
            data=safe_file(project,rel).read_bytes()
            if hashlib.sha256(data).hexdigest()!=digest:raise ValueError("Source changed during snapshot.")
            dest=folder/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
            if os.name!="nt":
                dest.chmod(0o644)
                for parent in dest.parents:
                    if parent==folder:break
                    parent.chmod(0o755)
        try:
            result=run_bounded(command(base,review["image"],name,folder,profile),300,env)
        finally:
            cleanup=run_bounded(base+["rm","-f","-v",name],20,env)
            if cleanup["timed_out"] or (cleanup["exit_code"]!=0 and "No such container" not in cleanup["output"]):
                raise ValueError("Container cleanup unconfirmed; inspect local Docker: "+name)
        from execution_engine import reported_test_count
        tests=reported_test_count(result["output"]) if profile=="python-test" else None
        success=result["exit_code"]==0 and not result["timed_out"]
        result.update({"profile":profile,"kind":kind,"snapshot_digest":review["digest"],
            "file_count":len(entries),"duration_seconds":round(time.monotonic()-start,3),
            "outcome":"timeout" if result["timed_out"] else "command_succeeded" if success else "command_failed",
            "reported_python_tests":tests,
            "verification":"Exit status only; inspect actual test output and coverage." if kind=="test" else "Build command exit status only; outputs discarded.",
            "tests_reported_success":bool(success and tests) if profile=="python-test" else None,
            "artifacts_retained":False})
        return result
