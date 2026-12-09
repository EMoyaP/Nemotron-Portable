"""Single-owner, incremental client adapter for an already started native PTY.

Source-checkout acceptance only. No shell launcher, HTTP route, model tool,
or authorization grant. The caller owns the verified native transport.
"""
import base64
import threading
import time

MAX_INPUT=4096
MAX_READ=4096

class PtyChannel:
    def __init__(self,session,request_id):
        if session.process is None or request_id not in session.pending or session.pending[request_id]!="command/exec":
            raise ValueError("An active, locally authorized PTY fixture is required.")
        self.session=session
        self.request_id=request_id
        self.process=session.process
        self.owner=threading.get_ident()
        self.offset={"stdout":0,"stderr":0}
        self.sequence=0
        self.exit_code=None
        self.finished=False
    def _owner(self):
        if threading.get_ident()!=self.owner:raise ValueError("PTY channel has a single RPC owner.")
        if not self.finished and self.session.process!=self.process:
            raise ValueError("PTY process identity changed.")
    def _finalize(self):
        if not self.finished and self.request_id in self.session.results:
            self.exit_code=self.session.finish(self.request_id)
            self.finished=True
    def _active(self):
        self._owner()
        self._finalize()
        if self.finished:raise ValueError("PTY already exited.")
    def _has_data(self):
        return any(len(self.session.output[s])>self.offset[s] for s in self.offset)
    def read(self,wait=.1):
        """Read a bounded next frame; no duplicate bytes or blocking idle read."""
        self._owner()
        if type(wait) not in (int,float) or not 0<=wait<=1:
            raise ValueError("Invalid PTY polling interval.")
        self._finalize()
        if not self.finished and not self._has_data() and wait:
            deadline=self.session.deadline
            self.session.deadline=min(deadline,time.monotonic()+wait)
            try:
                self.session.pump()
            except TimeoutError:
                if time.monotonic()>=deadline:raise
            finally:self.session.deadline=deadline
            self._finalize()
        frame={"sequence":self.sequence,"stdout":"","stderr":"","finished":False,"exit_code":None}
        self.sequence+=1
        for stream in self.offset:
            start=self.offset[stream]
            data=bytes(self.session.output[stream][start:start+MAX_READ])
            self.offset[stream]+=len(data)
            frame[stream]=base64.b64encode(data).decode("ascii")
        if self.finished and not self._has_data():
            frame.update(finished=True,exit_code=self.exit_code)
        return frame
    def write(self,data):
        self._active()
        if not isinstance(data,bytes) or not 0<len(data)<=MAX_INPUT:
            raise ValueError("Invalid PTY input size.")
        self.session.request("command/exec/write",{"processId":self.process,
            "deltaBase64":base64.b64encode(data).decode("ascii"),"closeStdin":False})
        self._finalize()
    def resize(self,cols,rows):
        self._active()
        if type(cols) is not int or type(rows) is not int or not 20<=cols<=300 or not 4<=rows<=100:
            raise ValueError("Invalid PTY size.")
        self.session.request("command/exec/resize",{"processId":self.process,"size":{"cols":cols,"rows":rows}})
        self._finalize()
    def close(self):
        """Explicit native termination, not a process-tree or transport-loss proof."""
        self._owner()
        self._finalize()
        if not self.finished:
            self.session.request("command/exec/terminate",{"processId":self.process})
            self.exit_code=self.session.finish(self.request_id)
            self.finished=True
        return self.exit_code
