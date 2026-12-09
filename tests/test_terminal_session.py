from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from terminal_session import TerminalSession

class LeaseTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.now=0
        self.channel=Mock()
        self.channel.close.return_value=1
        self.channel.read.return_value={"finished":False,"exit_code":None}
        self.resolve=Mock(return_value=self.root)
        self.confirm=Mock(return_value=True)
        self.factory=Mock(return_value=self.channel)
    def open(self,consent=True):
        return TerminalSession.open(self.resolve,"project",self.confirm,self.factory,
            consent=consent,idle_seconds=2,max_seconds=5,clock=lambda:self.now)
    def test_explicit_and_native_confirmation_before_factory(self):
        with self.assertRaises(ValueError):self.open(False)
        self.confirm.assert_not_called()
        self.confirm.return_value=False
        with self.assertRaises(ValueError):self.open()
        self.factory.assert_not_called()
    def test_workspace_revalidated(self):
        self.resolve.side_effect=[self.root,self.root/"changed"]
        with self.assertRaises(ValueError):self.open()
        self.factory.assert_not_called()
    def test_token_and_workspace_bound(self):
        s=self.open()
        token=s.credential()
        for workspace,key in (("other",token),("project","wrong"),("project","é"*len(token)),("project",None)):
            with self.assertRaises(ValueError):s.write(workspace,key,b"x")
        self.channel.write.assert_not_called()
        s.write("project",token,b"x")
        self.channel.write.assert_called_once_with(b"x")
    def test_idle_expiry_and_no_revival(self):
        s=self.open();token=s.credential()
        self.now=2
        self.assertEqual(s.expire(),"expired")
        self.assertEqual(s.expire(),"expired")
        self.channel.close.assert_called_once()
        with self.assertRaises(ValueError):s.heartbeat("project",token)
        with self.assertRaises(ValueError):s.credential()
    def test_heartbeat_cannot_extend_absolute_deadline(self):
        s=self.open();token=s.credential()
        for n in (1,2,3,4):
            self.now=n;s.heartbeat("project",token)
        self.now=5
        with self.assertRaises(ValueError):s.read("project",token)
        self.assertEqual(s.state,"expired")
        self.channel.close.assert_called_once()
    def test_poll_does_not_renew_and_wait_is_bounded(self):
        s=self.open();token=s.credential()
        self.now=1.75
        s.read("project",token,1)
        self.channel.read.assert_called_once_with(.25)
        self.now=2
        self.assertEqual(s.expire(),"expired")
    def test_exit_and_owner_cleanup(self):
        s=self.open();token=s.credential()
        self.channel.read.return_value={"finished":True,"exit_code":0}
        self.assertTrue(s.read("project",token)["finished"])
        self.assertEqual(s.state,"exited")
        self.assertEqual(s.owner_close(),"exited")
        self.channel.close.assert_not_called()
    def test_cleanup_failure_revokes_access(self):
        s=self.open();token=s.credential()
        self.channel.close.side_effect=OSError("fixture")
        self.now=2
        with self.assertRaises(OSError):s.expire()
        self.assertEqual(s.state,"cleanup_failed")
        with self.assertRaises(ValueError):s.write("project",token,b"x")
    def test_wrong_owner_rejected(self):
        s=self.open()
        with patch("terminal_session.threading.get_ident",return_value=-1):
            with self.assertRaises(ValueError):s.expire()
        self.channel.close.assert_not_called()
if __name__=="__main__":unittest.main()
