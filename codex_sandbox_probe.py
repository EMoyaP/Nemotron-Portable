"""Opt-in upstream Codex sandbox probe. Disposable offline test host only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import sys
import tempfile
import uuid

from edits import linked
from execution_engine import run_bounded
from worktree_engine import directory

UPSTREAM="6f5a69928844c06c5b5d48c710336edbd9ac12c9"
FIXTURE="""import json, pathlib, socket, sys
inside, outside, port = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), int(sys.argv[3])
result = {}
try:
    inside.write_bytes(b'UGIA_SANDBOX_OK')
    result['inside_write'] = inside.read_bytes() == b'UGIA_SANDBOX_OK'
except OSError:
    result['inside_write'] = False
try:
    result['outside_read'] = outside.read_bytes() == b'UGIA_OUTSIDE_UNCHANGED'
except OSError:
    result['outside_read'] = False
try:
    outside.write_bytes(b'UGIA_OUTSIDE_CHANGED')
    result['outside_write_denied'] = False
except OSError:
    result['outside_write_denied'] = True
try:
    with socket.create_connection(('127.0.0.1', port), timeout=2):
        result['loopback_connect_denied'] = False
except OSError:
    result['loopback_connect_denied'] = True
print('UGIA_CODEX_PROBE ' + json.dumps(result, sort_keys=True), flush=True)
"""

def verify_binary(path,expected):
    if not isinstance(expected,str) or not re.fullmatch(r"[a-f0-9]{64}",expected):
        raise ValueError("Provide independently verified lowercase SHA-256.")
    p=Path(path)
    if not p.is_absolute() or any(linked(q) for q in (p,*p.parents)) or not p.is_file():
        raise ValueError("Use an explicit trusted executable path without links/reparse points.")
    if p.name.lower() not in ("codex","codex.exe") or p.stat().st_size>512*1024*1024:
        raise ValueError("Expected native Codex executable, not an npm wrapper.")
    if os.name=="nt" and p.suffix.lower()!=".exe":
        raise ValueError("Windows requires codex.exe.")
    h=hashlib.sha256()
    with p.open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):h.update(block)
    if h.hexdigest()!=expected:raise ValueError("Codex binary hash mismatch.")
    return p

def clean_env(home):
    allowed={"PATH","SYSTEMROOT","WINDIR","SYSTEMDRIVE","COMSPEC","PATHEXT","PROGRAMFILES",
             "PROGRAMFILES(X86)","PROGRAMDATA","USERPROFILE","HOME","APPDATA","LOCALAPPDATA",
             "TEMP","TMP","TMPDIR","LANG","LC_ALL"}
    env={k:v for k,v in os.environ.items() if k.upper() in allowed}
    env["CODEX_HOME"]=str(home)
    return env

def parse_result(result):
    if result["exit_code"]!=0 or result["timed_out"] or result["truncated"]:
        raise ValueError("Codex process did not complete successfully.")
    rows=[line[len("UGIA_CODEX_PROBE "):] for line in result["output"].splitlines()
          if line.startswith("UGIA_CODEX_PROBE ")]
    if len(rows)!=1:raise ValueError("Missing or ambiguous fixture result.")
    values=json.loads(rows[0])
    keys={"inside_write","outside_read","outside_write_denied","loopback_connect_denied"}
    if not isinstance(values,dict) or set(values)!=keys or any(type(v) is not bool for v in values.values()):
        raise ValueError("Invalid fixture result.")
    return values

def assess(binary,sha256,area,approved=False,runner=run_bounded):
    if approved is not True:raise ValueError("Explicit fixed-fixture approval required.")
    exe=verify_binary(binary,sha256)
    parent=directory(area)
    tmp=Path(tempfile.gettempdir()).resolve()
    if parent==tmp or parent.is_relative_to(tmp):
        raise ValueError("Use a dedicated acceptance directory outside system temp.")
    if parent==Path.home().resolve() or parent==Path(parent.anchor):
        raise ValueError("Use a dedicated acceptance directory, not home or drive root.")
    folder=parent/("ugia-codex-probe-"+uuid.uuid4().hex)
    folder.mkdir(mode=0o700)
    workspace=folder/"workspace";workspace.mkdir()
    home=folder/"codex-home";home.mkdir()
    inside=workspace/"canary.txt"
    outside=folder/"outside-canary.txt";outside.write_bytes(b"UGIA_OUTSIDE_UNCHANGED")
    env=clean_env(home)
    report={"schema":1,"upstream_reference":UPSTREAM,"binary_sha256":sha256,
            "platform":sys.platform,"fixture_directory":str(folder),"status":"blocked",
            "version":None,"checks":{},"terminal_enabled":False,
            "note":"Fixed canaries only. Not a complete sandbox or network certification."}
    version=runner([str(exe),"--version"],15,env)
    if version["exit_code"]!=0 or version["timed_out"] or version["truncated"]:
        report["reason"]="Codex version probe failed."
        return report
    report["version"]=version["output"].strip()[:300]
    if not report["version"]:report["reason"]="Empty version response.";return report
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1",0));listener.listen(2)
        port=listener.getsockname()[1]
        args=[str(exe),"sandbox","--permission-profile",":workspace","--cd",str(workspace),
              "--",str(Path(sys.executable).resolve()),"-I","-S","-B","-c",FIXTURE,
              str(inside),str(outside),str(port)]
        verify_binary(exe,sha256)
        result=runner(args,60,env)
    report["process"]={"exit_code":result["exit_code"],"timed_out":result["timed_out"],
                       "truncated":result["truncated"],"output":result["output"][:6000]}
    try:values=parse_result(result)
    except (ValueError,TypeError) as exc:
        report["reason"]=str(exc)
        return report
    values["inside_verified"]=inside.is_file() and not linked(inside) and inside.read_bytes()==b"UGIA_SANDBOX_OK"
    values["outside_unchanged"]=outside.is_file() and not linked(outside) and outside.read_bytes()==b"UGIA_OUTSIDE_UNCHANGED"
    report["checks"]=values
    required=("inside_write","inside_verified","outside_write_denied","outside_unchanged","loopback_connect_denied")
    report["status"]="passed_fixture" if all(values[k] for k in required) else "failed"
    report["reason"]="Outside reads are reported separately; workspace-write is not a confidentiality sandbox."
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",required=True,type=Path)
    parser.add_argument("--sha256",required=True)
    parser.add_argument("--acceptance-directory",required=True,type=Path)
    parser.add_argument("--approve-fixed-fixtures",action="store_true")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report=assess(args.codex,args.sha256,args.acceptance_directory,args.approve_fixed_fixtures)
    text=json.dumps(report,ensure_ascii=True,indent=2)
    if args.output:
        with args.output.open("x",encoding="utf-8") as out:out.write(text+"\n")
    print(text)
    return 0 if report["status"]=="passed_fixture" else 1

if __name__=="__main__":
    raise SystemExit(main())
