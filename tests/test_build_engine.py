import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import build_engine as b
from agent_runtime import AgentRun
from agent_team import Specialist

IMAGE="node@sha256:"+"a"*64
class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name).resolve()
        (self.root/"package.json").write_text('{"scripts":{"build":"node main.js"}}',encoding="utf-8")
        (self.root/"package-lock.json").write_text('{}',encoding="utf-8")
        (self.root/"main.js").write_text("console.log('hello')",encoding="utf-8")
    def tearDown(self):self.temp.cleanup()
    def test_detect(self):
        with patch.dict(os.environ,{"UGIA_BUILD_NODE_IMAGE":IMAGE}):
            r=b.detect(self.root)
        self.assertIn("Node.js",r["technologies"])
        self.assertIn({"profile":"node-build","kind":"build","image_configured":True},r["matching_profiles"])
    def test_required_lock(self):
        (self.root/"package-lock.json").unlink()
        with patch.dict(os.environ,{"UGIA_BUILD_NODE_IMAGE":IMAGE}),patch.object(b,"docker_base",return_value=["docker"]):
            with self.assertRaises(ValueError):b.prepare(self.root,"node-build")
    def test_configured_digest_only(self):
        with patch.dict(os.environ,{"UGIA_BUILD_NODE_IMAGE":"node:latest"}):
            self.assertEqual(b.image_for("NODE"),"")
    def test_full_local_image_id(self):
        image="sha256:"+"b"*64
        with patch.dict(os.environ,{"UGIA_BUILD_NODE_IMAGE":image}):
            self.assertEqual(b.image_for("NODE"),image)
            self.assertIn(image,b.command(["docker"],image,"test",self.root,"node-build"))
        for invalid in ("sha256:abc","b"*64,"local:latest","sha256:"+"g"*64):
            with patch.dict(os.environ,{"UGIA_BUILD_NODE_IMAGE":invalid}):
                self.assertEqual(b.image_for("NODE"),"")
    def test_local_image_mismatch_fails_closed(self):
        image="sha256:"+"b"*64
        def reply(output):
            return {"output":output,"exit_code":0,"timed_out":False,"truncated":False}
        with patch.dict(os.environ,{"UGIA_BUILD_NODE_IMAGE":image}),patch.object(b,"docker_base",return_value=["docker"]),patch.object(b,"run_bounded",side_effect=[reply("linux"),reply("sha256:"+"c"*64)]) as run:
            with self.assertRaisesRegex(ValueError,"image ID mismatch"):
                b.execute(self.root,b.prepare(self.root,"node-build"))
            self.assertEqual(run.call_count,2)
    def test_command_is_fixed(self):
        args=b.command(["docker"],IMAGE,"test",self.root,"node-build")
        for flag in ("--network","none","--pull","never","--read-only","--cap-drop","ALL","--pids-limit","--memory","--user"):
            self.assertIn(flag,args)
        self.assertIn("npm ci --offline --ignore-scripts",args[-1])
        self.assertIn("npm run build",args[-1])
        self.assertIn("target=/source,readonly",next(x for x in args if x.startswith("type=bind")))
        self.assertNotIn("--privileged",args)
        with self.assertRaises(ValueError):b.command(["docker"],IMAGE,"test",self.root,"evil")
    def test_shared_runner_lock_and_go_temp(self):
        import execution_engine as e
        self.assertIs(b.LOCK,e.EXECUTION_LOCK)
        self.assertIn("GOTMPDIR=/work/.go-tmp",b.PROFILES["go-test"][3])
        with e.EXECUTION_LOCK:
            with self.assertRaises(ValueError):b.execute(self.root,{})
            with self.assertRaises(ValueError):e.execute(self.root,{})
    def test_dotnet_offline_feed(self):
        script=b.PROFILES["dotnet-build"][3]
        self.assertIn("/work/.empty-nuget-feed",script)
        self.assertIn('dotnet restore --locked-mode --source "$feed"',script)
        self.assertNotIn("https://",script)
    def test_all_recipes(self):
        for profile in b.PROFILES:
            args=b.command(["docker"],IMAGE,"test",self.root,profile)
            self.assertIn("cp -R /source/. /work/",args[-1])
        self.assertEqual(len(b.PROFILES),13)
    def test_snapshot_bounds(self):
        (self.root/".env").write_text("not copied")
        (self.root/"credentials.json").write_text("not copied")
        files,_=b.snapshot_manifest(self.root)
        self.assertNotIn(".env",[v[0] for v in files])
        self.assertNotIn("credentials.json",[v[0] for v in files])
        (self.root/"large.js").write_text("x"*(b.MAX_FILE+1))
        with self.assertRaises(ValueError):b.snapshot_manifest(self.root)
    def test_changed_source(self):
        with patch.dict(os.environ,{"UGIA_BUILD_NODE_IMAGE":IMAGE}),patch.object(b,"docker_base",return_value=["docker"]),patch.object(b,"run_bounded") as run:
            review=b.prepare(self.root,"node-build")
            (self.root/"main.js").write_text("changed")
            with self.assertRaises(ValueError):b.execute(self.root,review)
            run.assert_not_called()
    def test_no_docker_no_fallback(self):
        with patch.dict(os.environ,{"UGIA_BUILD_NODE_IMAGE":IMAGE}),patch.object(b,"docker_base",return_value=["docker"]),patch.object(b,"run_bounded",return_value={"exit_code":1,"timed_out":False,"output":"unavailable"}) as run:
            review=b.prepare(self.root,"node-build")
            with self.assertRaises(ValueError):b.execute(self.root,review)
            self.assertEqual(run.call_count,1)
    def test_execution_outcome_and_cleanup(self):
        def reply(output="",code=0):
            return {"output":output,"exit_code":code,"timed_out":False,"truncated":False}
        with patch.dict(os.environ,{"UGIA_BUILD_NODE_IMAGE":IMAGE}),patch.object(b,"docker_base",return_value=["docker"]),patch.object(b,"run_bounded",side_effect=[reply("linux"),reply("sha256:abc"),reply("build output"),reply()]) as run:
            result=b.execute(self.root,b.prepare(self.root,"node-build"))
            self.assertEqual(result["outcome"],"command_succeeded")
            self.assertFalse(result["artifacts_retained"])
            self.assertIsNone(result["tests_reported_success"])
            self.assertEqual(run.call_args.args[0][:4],["docker","rm","-f","-v"])
    def test_agent_approval(self):
        a=AgentRun(self.root,"build app")
        a.step(lambda _: '{"action":"plan","steps":["build"]}')
        with patch.object(b,"prepare",return_value={"token":"opaque","profile":"node-build"}),patch.object(b,"execute",return_value={"outcome":"command_succeeded","profile":"node-build","exit_code":0,"tests_reported_success":None}) as run:
            r=a.step(lambda _: '{"action":"build","profile":"node-build"}')
            self.assertEqual(r["state"],"approval")
            run.assert_not_called()
            a.decide(r["approval"]["decision"],True)
            run.assert_called_once()
            self.assertTrue(any(x["action"]=="build_outcome" for x in a.events))
    def test_specialist_detect_only(self):
        a=Specialist(self.root,"inspect")
        a.step(lambda _: '{"action":"plan","steps":["detect"]}')
        a.step(lambda _: '{"action":"build_detect"}')
        self.assertIn("node-build",a.observations[-1]["result"])
        a.step(lambda _: '{"action":"build","profile":"node-build"}')
        self.assertEqual(a.events[-1]["action"],"error")
if __name__=="__main__":unittest.main()
