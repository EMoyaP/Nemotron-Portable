import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import claude_compat as c
from mcp_compat import Approvals
class CompatTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name).resolve();self.p=self.root/"qa";self.p.mkdir()
        (self.p/"CLAUDE.md").write_text("QA base",encoding="utf-8")
        for folder in (".claude/skills/api/references",".claude/rules",".claude/agents"):
            (self.p/folder).mkdir(parents=True)
        (self.p/".claude/skills/api/SKILL.md").write_text("---\nname: api\n---\nBruno",encoding="utf-8")
        (self.p/".claude/skills/api/references/ref.md").write_text("REST",encoding="utf-8")
        (self.p/".claude/rules/global.md").write_text("Trazabilidad",encoding="utf-8")
        (self.p/".claude/rules/front.md").write_text("---\npaths:\n  - ui/**\n---\nNo incluir",encoding="utf-8")
        (self.p/".claude/agents/a.md").write_text("Agent",encoding="utf-8")
        fixture=Path(__file__).with_name("mcp_fixture.py").resolve()
        (self.p/".mcp.json").write_text(json.dumps({"mcpServers":{"qa":{"command":sys.executable,"args":[str(fixture)]},"remote":{"type":"http","url":"https://example.invalid"}}}),encoding="utf-8")
    def tearDown(self):self.temp.cleanup()
    def test_inventory(self):
        self.assertEqual(c.projects(self.root),["qa"]);i=c.inventory(self.p);self.assertEqual(i["skills"][0]["name"],"api");self.assertEqual(len(i["agents"]),1);self.assertFalse(i["servers"][1]["supported"])
    def test_context(self):
        s=c.context(self.p,".claude/skills/api/SKILL.md",[".claude/skills/api/references/ref.md"])
        for expected in ("QA base","Bruno","REST","Trazabilidad"):self.assertIn(expected,s)
        self.assertNotIn("No incluir",s)
    def test_escape(self):
        with self.assertRaises(ValueError):c.project(self.root,"../")
        with self.assertRaises(ValueError):c.context(self.p,".claude/skills/api/SKILL.md",["CLAUDE.md"])
    def test_metadata_crlf(self):
        path=self.p/".claude/rules/windows.md"
        path.write_bytes(b"---\r\npaths:\r\n  - ui/**\r\n---\r\nWindows rule")
        self.assertIn("paths:\n",c.read(self.p,".claude/rules/windows.md"))
        self.assertTrue(next(r for r in c.inventory(self.p)["rules"] if r["path"].endswith("windows.md"))["conditional"])
        self.assertNotIn("Windows rule",c.context(self.p))
    def test_metadata_boundary(self):
        for path in ("../outside.md","C:/outside.md",".claude/skills/api/references/credentials.json",".git/config"):
            with self.assertRaises(ValueError):c.safe(self.p,path)
        with self.assertRaises(ValueError):c.project(self.root,"qa/.claude")
        self.assertTrue(c.safe(self.p,".mcp.json").is_file())
    def test_mcp(self):
        a=Approvals();p=a.prepare(self.p,"qa","list");self.assertEqual(a.approve(p["token"])["tools"][0]["name"],"qa_echo")
        with self.assertRaises(ValueError):a.approve(p["token"])
        p=a.prepare(self.p,"qa","call","qa_echo",{"message":"REST OK"})
        self.assertEqual(a.approve(p["token"])["result"]["content"][0]["text"],"REST OK")
    def test_remote_denied(self):
        with self.assertRaises(ValueError):Approvals().prepare(self.p,"remote","list")
    def test_unknown_tool(self):
        a=Approvals();p=a.prepare(self.p,"qa","call","unknown",{})
        with self.assertRaises(ValueError):a.approve(p["token"])
if __name__=="__main__":unittest.main()
