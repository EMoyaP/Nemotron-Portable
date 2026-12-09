"""Local PTY session lease; in-process acceptance boundary, not an HTTP API.

The trusted owner supplies native confirmation and an already verified channel
factory. No command, executable, permission policy or RPC method is accepted
from a session client. The owner must tick expire() even when no client polls.
"""
import math
import secrets
import threading
import time
from pathlib import Path

class TerminalSession:
    def __init__(self,workspace_id,workspace,channel,idle_seconds,max_seconds,clock):
        self._owner=threading.get_ident()
        self.workspace_id=workspace_id
        self.workspace=workspace
        self.channel=channel
        self._clock=clock
        self._idle_seconds=idle_seconds
        self._token=secrets.token_urlsafe(32)
        now=clock()
        self._absolute=now+max_seconds
        self._idle=min(self._absolute,now+idle_seconds)
        self.state="active"
        self.exit_code=None
    @classmethod
    def open(cls,resolve,workspace_id,confirm,make_channel,consent=False,
             idle_seconds=30,max_seconds=3600,clock=time.monotonic):
        if consent is not True:raise ValueError("Explicit local operator consent required.")
        if not isinstance(workspace_id,str) or not 1<=len(workspace_id)<=240:
            raise ValueError("Invalid authorized workspace identifier.")
        for n in (idle_seconds,max_seconds):
            if type(n) not in (int,float) or not math.isfinite(n):
                raise ValueError("Invalid session lifetime.")
        if not 0<idle_seconds<=max_seconds<=3600:
            raise ValueError("Invalid session lifetime.")
        project=Path(resolve(workspace_id))
        if not project.is_absolute() or not project.is_dir():
            raise ValueError("Authorized workspace unavailable.")
        # Native UI confirmation is the responsibility of the trusted caller.
        # CI supplies an explicit synthetic approval, not a real user gesture.
        if confirm(project) is not True:raise ValueError("Local operator declined terminal.")
        if Path(resolve(workspace_id))!=project:
            raise ValueError("Workspace changed during confirmation.")
        channel=make_channel(project)
        return cls(workspace_id,project,channel,idle_seconds,max_seconds,clock)
    def _check_owner(self):
        if threading.get_ident()!=self._owner:
            raise ValueError("Terminal session requires its single local RPC owner.")
    def credential(self):
        self._check_owner()
        if self.state!="active":raise ValueError("Terminal session unavailable.")
        # Do not log, persist, return through a status endpoint or give to agents.
        return self._token
    def _authenticate(self,workspace_id,token):
        self._check_owner()
        if (workspace_id!=self.workspace_id or not isinstance(token,str) or
            not token.isascii() or len(token)!=len(self._token) or
            not secrets.compare_digest(token,self._token)):
            raise ValueError("Terminal session authorization failed.")
        self.expire()
        if self.state!="active":raise ValueError("Terminal session unavailable.")
    def _close(self,reason):
        self._check_owner()
        if self.state!="active":return self.state
        # Revoke access before termination. Failure is explicit and requires
        # trusted owner transport cleanup, never a successful status.
        self.state="closing"
        try:
            self.exit_code=self.channel.close()
        except Exception:
            self.state="cleanup_failed"
            raise
        self.state=reason
        return self.state
    def expire(self):
        self._check_owner()
        if self.state=="active" and self._clock()>=min(self._idle,self._absolute):
            self._close("expired")
        return self.state
    def heartbeat(self,workspace_id,token):
        self._authenticate(workspace_id,token)
        self._idle=min(self._absolute,self._clock()+self._idle_seconds)
    def read(self,workspace_id,token,wait=.1):
        self._authenticate(workspace_id,token)
        # Bound idle polling by the remaining lease, not only the caller's wait.
        if type(wait) not in (int,float) or not math.isfinite(wait) or not 0<=wait<=1:
            raise ValueError("Invalid terminal polling interval.")
        remaining=max(0,min(self._idle,self._absolute)-self._clock())
        frame=self.channel.read(min(wait,remaining))
        if frame["finished"]:
            self.exit_code=frame["exit_code"]
            self.state="exited"
        else:self.expire()
        return frame
    def write(self,workspace_id,token,data):
        self._authenticate(workspace_id,token)
        self.channel.write(data)
        self.expire()
    def resize(self,workspace_id,token,cols,rows):
        self._authenticate(workspace_id,token)
        self.channel.resize(cols,rows)
        self.expire()
    def close(self,workspace_id,token):
        self._authenticate(workspace_id,token)
        return self._close("closed")
    def owner_close(self):
        """Trusted owner shutdown; never exposed as a client action."""
        return self._close("closed")
