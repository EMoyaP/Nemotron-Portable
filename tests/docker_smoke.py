"""Real Docker smoke checks using fixed first-party fixtures and approved local digests."""
import argparse
import json
import re
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import execution_engine as e
import build_engine as b

PYTHON_TESTS="""import os
from pathlib import Path
import unittest
from sample import double
class Smoke(unittest.TestCase):
    def test_function(self):
        self.assertEqual(double(21),42)
    def test_user_and_capabilities(self):
        self.assertEqual(os.getuid(),65534)
        status=dict(line.split(':',1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
        self.assertEqual(int(status['CapEff'].strip(),16),0)
        self.assertEqual(status['NoNewPrivs'].strip(),'1')
    def test_network_and_socket(self):
        self.assertEqual(set(os.listdir('/sys/class/net')),{'lo'})
        self.assertFalse(Path('/var/run/docker.sock').exists())
    def test_source_readonly_and_tmp(self):
        source=Path('/workspace') if Path('/workspace/sample.py').exists() else Path('/source')
        self.assertTrue((source/'sample.py').is_file())
        with self.assertRaises(OSError):
            (source/'unexpected.txt').write_text('must fail')
        p=Path('/tmp/ugia-smoke-check')
        p.write_text('ok')
        self.assertEqual(p.read_text(),'ok')
        p.unlink()
"""

def write(root,files):
    for name,value in files.items():
        p=root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(value,encoding="utf-8")

FIXTURES=Path(__file__).resolve().parent / "fixtures" / "offline-smoke"

def fixture_files(family):
    folder=FIXTURES/family
    return {p.relative_to(folder).as_posix():p.read_text(encoding="utf-8") for p in folder.rglob("*") if p.is_file() and p.name!="Dockerfile"}

def run(family,root,dotnet_lock=None):
    rows=[]
    def execute(profile,expected=True,marker=None,output_regex=None):
        engine=e if profile=="python-unittest" else b
        before={p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob("*") if p.is_file()}
        result=engine.execute(root,engine.prepare(root,profile))
        print(json.dumps(result),flush=True)
        if result["timed_out"] or result["truncated"] or (result["exit_code"]==0)!=expected:
            raise AssertionError(result)
        if profile=="python-unittest" and (result["reported_tests"]!=4 or result["passed"]!=expected):
            raise AssertionError(result)
        if profile=="python-test" and (result["reported_python_tests"]!=4 or not result["tests_reported_success"]):
            raise AssertionError(result)
        if marker and marker not in result["output"]:raise AssertionError(result)
        if output_regex and not re.search(output_regex,result["output"]):raise AssertionError(result)
        after={p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob("*") if p.is_file()}
        if before!=after:raise AssertionError("Source changed")
        rows.append(result)
    if family=="python":
        write(root,{"sample.py":"def double(x): return x*2\n","tests/test_smoke.py":PYTHON_TESTS})
        execute("python-unittest")
        execute("python-test")
        write(root,{"sample.py":"def double(x): return x*3\n"})
        execute("python-unittest",False)
    elif family=="node":
        pkg={"name":"ugia-smoke","version":"1.0.0","scripts":{"build":"node --check index.js","test":"node --test --test-reporter=tap index.test.js"}}
        lock={"name":"ugia-smoke","version":"1.0.0","lockfileVersion":3,"requires":True,"packages":{"":{"name":"ugia-smoke","version":"1.0.0"}}}
        write(root,{"package.json":json.dumps(pkg),"package-lock.json":json.dumps(lock),
            "index.js":"exports.double = x => x * 2;\n",
            "index.test.js":"const test=require('node:test'); const assert=require('node:assert/strict'); const {double}=require('./index'); test('double',()=>assert.equal(double(21),42));\n"})
        execute("node-build")
        execute("node-test",marker="# pass 1")
        write(root,{"index.js":"exports.double = x => x * 3;\n"})
        execute("node-test",False,"# fail 1")
    elif family=="go":
        write(root,{"go.mod":"module example.org/ugiasmoke\n\ngo 1.22\n","sample.go":"package smoke\nfunc Double(x int) int { return x*2 }\n",
            "sample_test.go":'package smoke\nimport "testing"\nfunc TestDouble(t *testing.T) { if Double(21)!=42 {t.Fatal("incorrect")} }\n'})
        execute("go-build")
        execute("go-test",marker="ok")
        write(root,{"sample.go":"package smoke\nfunc Double(x int) int { return x*3 }\n"})
        execute("go-test",False,"TestDouble")
    elif family=="rust":
        write(root,{"Cargo.toml":'[package]\nname = "ugia-smoke"\nversion = "0.1.0"\nedition = "2021"\n',
            "Cargo.lock":'version = 4\n\n[[package]]\nname = "ugia-smoke"\nversion = "0.1.0"\n',
            "src/lib.rs":"pub fn double(x: i32) -> i32 { x*2 }\n#[cfg(test)] mod tests { use super::*; #[test] fn check_double() { assert_eq!(double(21),42); } }\n"})
        execute("rust-build")
        execute("rust-test",marker="1 passed; 0 failed")
        write(root,{"src/lib.rs":"pub fn double(x: i32) -> i32 { x*3 }\n#[cfg(test)] mod tests { use super::*; #[test] fn check_double() { assert_eq!(double(21),42); } }\n"})
        execute("rust-test",False,"0 passed; 1 failed")
    elif family=="dotnet":
        write(root,{"Smoke.csproj":'<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net10.0</TargetFramework><OutputType>Library</OutputType><RestorePackagesWithLockFile>true</RestorePackagesWithLockFile></PropertyGroup></Project>\n',
            "packages.lock.json":json.dumps({"version":1,"dependencies":{"net10.0":{}}}),
            "Sample.cs":"public static class Sample { public static int Double(int x) => x*2; }\n"})
        execute("dotnet-build")
        write(root,{"Sample.cs":"public static class Sample { public static int Double(int x) => \"invalid\"; }\n"})
        execute("dotnet-build",False,"CS0029")
        if dotnet_lock is None:raise ValueError("Supply the lockfile generated during trusted .NET fixture provisioning.")
        write(root,fixture_files("dotnet"))
        write(root,{"packages.lock.json":dotnet_lock.read_text(encoding="utf-8")})
        execute("dotnet-build")
        execute("dotnet-test",output_regex=r"Failed:\s*0,\s*Passed:\s*1,\s*Skipped:\s*0,\s*Total:\s*1")
        write(root,{"Sample.cs":(FIXTURES/"dotnet"/"Sample.cs").read_text(encoding="utf-8").replace("21*2","21*3")})
        execute("dotnet-test",False,output_regex=r"Failed:\s*1,\s*Passed:\s*0,\s*Skipped:\s*0,\s*Total:\s*1")
    elif family=="maven":
        write(root,fixture_files("maven"))
        execute("maven-build")
        execute("maven-test",marker="Tests run: 1, Failures: 0, Errors: 0, Skipped: 0")
        write(root,{"src/main/java/org/ugia/Sample.java":"package org.ugia; public class Sample { public static int twice(int n) { return n*3; } }\n"})
        execute("maven-test",False,"Tests run: 1, Failures: 1, Errors: 0, Skipped: 0")
    elif family=="cmake":
        cmakelists="""cmake_minimum_required(VERSION 3.16)
project(ugia_smoke LANGUAGES C CXX)
set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)
enable_testing()
add_executable(ugia_c sample.c)
add_executable(ugia_cpp sample.cpp)
add_test(NAME ugia_c COMMAND ugia_c)
add_test(NAME ugia_cpp COMMAND ugia_cpp)
"""
        write(root,{"CMakeLists.txt":cmakelists,
            "sample.c":"int main(void) { return 21*2 == 42 ? 0 : 1; }\n",
            "sample.cpp":"int main() { return 21*2 == 42 ? 0 : 1; }\n"})
        execute("cmake-build")
        execute("cmake-test",marker="100% tests passed")
        write(root,{"sample.cpp":"int main() { return 21*3 == 42 ? 0 : 1; }\n"})
        execute("cmake-test",False,"50% tests passed")
        write(root,{"sample.cpp":"#error UGIA_EXPECTED_COMPILE_FAILURE\n"})
        execute("cmake-build",False,"UGIA_EXPECTED_COMPILE_FAILURE")
        write(root,{"CMakeLists.txt":cmakelists.replace("add_test(NAME ugia_c COMMAND ugia_c)\n","").replace("add_test(NAME ugia_cpp COMMAND ugia_cpp)\n",""),
            "sample.cpp":"int main() { return 0; }\n"})
        execute("cmake-test",False,"No tests were found")
    else:raise ValueError("Unknown smoke family.")
    return rows

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("family",choices=("python","node","go","rust","dotnet","cmake","maven"))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--dotnet-lock",type=Path,help="Lockfile from the trusted provisioned .NET smoke image.")
    args=parser.parse_args()
    if args.family=="dotnet" and (args.dotnet_lock is None or not args.dotnet_lock.is_file()):parser.error("Provide --dotnet-lock from provisioning.")
    if args.output.exists():parser.error("Output already exists.")
    image=b.image_for(args.family.upper())
    if not image:parser.error("Set the appropriate approved UGIA_BUILD_*_IMAGE digest.")
    if args.family=="python" and image!=e.configured_image():parser.error("UGIA_TEST_IMAGE must match Python build image.")
    with tempfile.TemporaryDirectory(prefix="ugia-smoke-source-") as directory:
        rows=run(args.family,Path(directory).resolve(),args.dotnet_lock)
    with args.output.open("x",encoding="utf-8") as out:
        json.dump({"family":args.family,"image":image,"results":rows},out,indent=2)
if __name__=="__main__":main()
