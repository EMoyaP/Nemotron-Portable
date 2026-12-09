"""Single-owner PTY session supervisor. Source-checkout acceptance only.

The trusted caller creates the lease on this worker and owns transport cleanup.
Client requests are typed operations, never arbitrary callables or RPC methods.
No HTTP service, permission grant or automatic command launch.
"""
from concurrent.futures import Future, TimeoutError
import queue
import threading
import time

QUEUE_LIMIT=16
TICK=.05
OPS={"heartbeat":0,"read":1,"write":1,"resize":2,"close":0}

class TerminalSupervisor:
    def __init__(self,open_session):
        self._factory=open_session
        self._queue=queue.Queue(maxsize=QUEUE_LIMIT)
        self._stop=threading.Event()
        self._done=threading.Event()
        self._ready=Future()
        self._gate=threading.Lock()
        self._summary=None
        self._worker=threading.Thread(target=self._run,name="ugia-terminal-owner",daemon=True)
        self._worker.start()
    def credential(self,timeout=10):
        """Trusted caller only; never a public status method."""
        try:return self._ready.result(timeout=timeout)
        except TimeoutError:
            self._stop.set()
            raise ValueError("Terminal initialization deadline exceeded.") from None
    def _run(self):
        session=None
        failed=False
        try:
            if self._stop.is_set():raise ValueError("Terminal opening cancelled.")
            session=self._factory()
            self._ready.set_result(session.credential())
            while not self._stop.is_set():
                if session.expire()!="active":break
                try:item=self._queue.get(timeout=TICK)
                except queue.Empty:continue
                op,workspace,token,args,future=item
                if not future.set_running_or_notify_cancel():continue
                if self._stop.is_set():
                    future.set_exception(ValueError("Terminal supervisor stopping."))
                    break
                try:
                    value=getattr(session,op)(workspace,token,*args)
                    future.set_result(value)
                except ValueError:
                    # Reject invalid client requests without exposing details.
                    future.set_exception(ValueError("Terminal request rejected."))
                    if session.state=="cleanup_failed":raise
                except Exception:
                    future.set_exception(ValueError("Terminal operation failed."))
                    raise
                if session.state!="active":break
        except Exception:
            failed=True
            if not self._ready.done():
                self._ready.set_exception(ValueError("Terminal initialization failed."))
        finally:
            if session is not None:
                try:session.owner_close()
                except Exception:failed=True
            # Serialize shutdown with enqueue. Every queued request receives a
            # result or rejection; no request is silently left waiting.
            with self._gate:
                self._stop.set()
                while True:
                    try:_,_,_,_,future=self._queue.get_nowait()
                    except queue.Empty:break
                    if not future.done():future.set_exception(ValueError("Terminal session closed."))
                self._summary={"state":session.state if session is not None else "startup_failed",
                    "exit_code":session.exit_code if session is not None else None,
                    "worker_failed":failed}
                self._done.set()
    def request(self,op,workspace,token,*args,timeout=3):
        if not isinstance(op,str) or op not in OPS or len(args)!=OPS[op]:
            raise ValueError("Invalid terminal operation.")
        # Validate before enqueue; never store unbounded client data.
        if not isinstance(workspace,str) or len(workspace)>240 or not isinstance(token,str) or len(token)>64:
            raise ValueError("Invalid terminal credentials.")
        if op=="read" and (type(args[0]) not in (int,float) or not 0<=args[0]<=1):
            raise ValueError("Invalid polling interval.")
        if op=="write" and (not isinstance(args[0],bytes) or not 0<len(args[0])<=4096):
            raise ValueError("Invalid terminal input.")
        if op=="resize" and (type(args[0]) is not int or type(args[1]) is not int or not 20<=args[0]<=300 or not 4<=args[1]<=100):
            raise ValueError("Invalid terminal size.")
        future=Future()
        with self._gate:
            if self._stop.is_set() or self._done.is_set():raise ValueError("Terminal supervisor closed.")
            try:self._queue.put_nowait((op,workspace,token,args,future))
            except queue.Full:raise ValueError("Terminal request queue full.") from None
        try:return future.result(timeout=timeout)
        except TimeoutError:
            # If it has started, result is ambiguous; revoke the whole session.
            # Do not retry a write, which could execute input twice.
            if not future.cancel():self._stop.set()
            raise ValueError("Terminal request timed out; do not retry input.") from None
    def wait(self,timeout=5):
        """Trusted caller waits for automatic expiry or shutdown."""
        if not self._done.wait(timeout):raise ValueError("Terminal owner still active; cleanup unconfirmed.")
        self._worker.join(timeout=.25)
        if self._worker.is_alive():raise ValueError("Terminal worker closure unconfirmed.")
        return dict(self._summary)
    def shutdown(self,timeout=5):
        self._stop.set()
        return self.wait(timeout)
