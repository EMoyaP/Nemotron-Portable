from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import manual_terminal as m

class TerminalTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.system=self.root/"system"
        self.system.mkdir()
        for parts in m.SHELLS.values():
            exe=self.system.joinpath(*parts)
            exe.parent.mkdir(parents=True,exist_ok=True)
            exe.touch()
        self.project=self.root/"workspace"
        self.project.mkdir()
        self.confirm=Mock(return_value=True)
        self.process=Mock()
        self.process.poll.return_value=None
        self.spawn=Mock(return_value=self.process)
        self.manager=m.ManualTerminals(self.root/"confirm.ps1",lambda:self.system,self.confirm,self.spawn)
        self.resolve=Mock(return_value=self.project)
    def test_requires_explicit_consent(self):
        with self.assertRaises(ValueError):self.manager.launch(self.resolve,"id","cmd")
        self.confirm.assert_not_called()
        self.spawn.assert_not_called()
    def test_no_client_command_or_shell_injection(self):
        for kind in ("cmd /c echo test","powershell -Command X",None,"other"):
            with self.assertRaises(ValueError):self.manager.launch(self.resolve,"id",kind,True)
        self.spawn.assert_not_called()
    def test_native_confirmation_cancel(self):
        self.confirm.return_value=False
        self.assertTrue(self.manager.launch(self.resolve,"id","cmd",True)["cancelled"])
        self.spawn.assert_not_called()
    def test_fixed_argv_and_environment(self):
        with patch.dict(m.os.environ,{"UGIA_LLM_API_KEY":"fake","OPENAI_API_KEY":"fake","PATH":"trusted"},clear=True):
            result=self.manager.launch(self.resolve,"id","powershell",True)
        args,kw=self.spawn.call_args
        self.assertEqual(args[0],[str(self.system.joinpath(*m.SHELLS["powershell"])),"-NoLogo","-NoProfile"])
        self.assertFalse(kw["shell"])
        self.assertEqual(kw["cwd"],str(self.project))
        self.assertEqual(kw["env"],{"PATH":"trusted"})
        self.assertFalse(result["embedded"])
        self.assertTrue(result["manual_only"])
        self.assertEqual(self.resolve.call_count,2)
    def test_revalidate_after_confirmation(self):
        self.resolve.side_effect=[self.project,self.root]
        with self.assertRaises(ValueError):self.manager.launch(self.resolve,"id","cmd",True)
        self.spawn.assert_not_called()
    def test_status_scope_and_prune(self):
        self.manager.launch(self.resolve,"id","cmd",True)
        self.assertEqual(len(self.manager.status(self.project)["windows"]),1)
        self.assertEqual(self.manager.status(self.root)["windows"],[])
        self.process.poll.return_value=0
        self.assertEqual(self.manager.status(self.project)["active_total"],0)
    def test_limit(self):
        for _ in range(m.MAX_WINDOWS):self.manager.launch(self.resolve,"id","cmd",True)
        with self.assertRaises(ValueError):self.manager.launch(self.resolve,"id","cmd",True)
        self.assertEqual(self.spawn.call_count,m.MAX_WINDOWS)
    def test_missing_executable(self):
        self.system.joinpath(*m.SHELLS["cmd"]).unlink()
        with self.assertRaises(ValueError):self.manager.launch(self.resolve,"id","cmd",True)
        self.confirm.assert_not_called()
if __name__=="__main__":unittest.main()
