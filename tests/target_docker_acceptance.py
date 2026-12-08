"""Explicit, offline Docker target acceptance for fixed first-party smoke fixtures."""
import argparse
import contextlib
import datetime
import io
import json
import platform
from pathlib import Path
import tempfile

import docker_smoke as smoke
import execution_engine as e
import build_engine as b

FAMILIES=("python","node","go","rust","dotnet","cmake","maven")
VERSION="0.20.5"

def preflight():
    base=e.docker_base()
    env=e.docker_env()
    result=e.run_bounded(base+["info","--format","{{.OSType}}|{{.KernelVersion}}|{{.ServerVersion}}"],15,env)
    if result["exit_code"]!=0 or result["timed_out"] or result["truncated"]:
        raise ValueError("Local Docker information unavailable; no host fallback.")
    parts=result["output"].strip().split("|")
    if len(parts)!=3 or parts[0]!="linux" or not all(parts):
        raise ValueError("Local Linux Docker engine required.")
    return base,env,{"os_type":parts[0],"kernel_version":parts[1],"server_version":parts[2]}

def assess(families,dotnet_lock=None):
    if not families or len(set(families))!=len(families) or any(x not in FAMILIES for x in families):
        raise ValueError("Select distinct supported families.")
    report={"schema":1,"suite_version":VERSION,
            "utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "host_system":platform.system(),"host_release":platform.release(),
            "host_machine":platform.machine(),"docker":None,"preflight_error":None,
            "selected_families":list(families),"families":[]}
    try:
        base,env,report["docker"]=preflight()
    except (OSError,ValueError,RuntimeError) as exc:
        report["preflight_error"]=str(exc)
    for family in families:
        image=b.image_for(family.upper())
        row={"family":family,"approved_image":image or None,"inspected_image_id":None,
             "status":"blocked","reason":None,"checks":[]}
        report["families"].append(row)
        if report["preflight_error"]:
            row["reason"]="Docker preflight failed"
            continue
        if not image:
            row["reason"]="Missing approved immutable image"
            continue
        if family=="python" and image!=e.configured_image():
            row["reason"]="UGIA_TEST_IMAGE must match the approved Python repository digest"
            continue
        if family=="dotnet" and (dotnet_lock is None or not dotnet_lock.is_file()):
            row["reason"]="Missing approved fixture NuGet lockfile"
            continue
        try:
            inspected=e.run_bounded(base+["image","inspect","--format","{{.Id}}",image],15,env)
            identity=inspected["output"].strip()
            if (inspected["exit_code"]!=0 or inspected["timed_out"] or inspected["truncated"]
                    or not b.IMAGE.fullmatch(identity) or not identity.startswith("sha256:")
                    or (image.startswith("sha256:") and identity!=image)):
                row["reason"]="Approved image not available or identity not confirmed"
                continue
            row["inspected_image_id"]=identity
        except (OSError,ValueError,RuntimeError) as exc:
            row["reason"]=str(exc)
            continue
        log=io.StringIO()
        try:
            with tempfile.TemporaryDirectory(prefix="ugia-target-fixture-") as directory:
                with contextlib.redirect_stdout(log):
                    row["checks"]=smoke.run(family,Path(directory).resolve(),dotnet_lock)
            if not row["checks"]:
                raise AssertionError("No checks returned")
            row["status"]="passed"
        except (OSError,ValueError,RuntimeError,AssertionError) as exc:
            row["status"]="failed"
            row["reason"]=str(exc)[:16000]
            row["failure_log"]=log.getvalue()[-100000:]
    report["selected_passed"]=all(row["status"]=="passed" for row in report["families"])
    report["full_matrix_passed"]=set(families)==set(FAMILIES) and report["selected_passed"]
    report["windows_full_matrix_passed"]=report["host_system"]=="Windows" and report["full_matrix_passed"]
    report["note"]="Fixed synthetic fixture results only. Not WSL backend attestation, model validation, security certification or general project compatibility."
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family",choices=FAMILIES,action="append")
    parser.add_argument("--dotnet-lock",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--approve-fixed-fixtures",action="store_true",help="Authorize only the fixed first-party synthetic fixture executions.")
    args=parser.parse_args()
    if not args.approve_fixed_fixtures:parser.error("Explicit --approve-fixed-fixtures required after reviewing fixture code and images.")
    if args.output.exists():parser.error("Output already exists.")
    if args.family and len(args.family)!=len(set(args.family)):parser.error("Duplicate family.")
    report=assess(tuple(args.family or FAMILIES),args.dotnet_lock)
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(report,out,ensure_ascii=False,indent=2)
    for row in report["families"]:
        print(row["family"]+": "+row["status"])
    return 0 if report["selected_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
