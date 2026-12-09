"""Manual native Windows consoles; no command or terminal input over HTTP."""
import ctypes
import os
from pathlib import Path
import subprocess
import threading
import time
import uuid

SHELLS={"powershell":("WindowsPowerShell","v1.0","powershell.exe"),"cmd":("cmd.exe",)}
ARGS={"powershell":["-NoLogo","-NoProfile"],"cmd":["/D"]}
LABELS={"powershell":"Windows PowerShell","cmd":"CMD"}
MAX_WINDOWS=4
ENV_KEYS={"PATH","PATHEXT","SYSTEMROOT","WINDIR","SYSTEMDRIVE","COMSPEC",
          "USERPROFILE","HOMEDRIVE","HOMEPATH","USERNAME","USERDOMAIN",
          "APPDATA","LOCALAPPDATA","TEMP","TMP","PROGRAMFILES","PROGRAMFILES(X86)",
          "PROGRAMW6432","PROGRAMDATA","PUBLIC","COMMONPROGRAMFILES",
          "COMMONPROGRAMFILES(X86)","COMMONPROGRAMW6432","OS","NUMBER_OF_PROCESSORS",
          "PROCESSOR_ARCHITECTURE","PROCESSOR_IDENTIFIER","PSMODULEPATH"}

def console_env(source):
    return {k:v for k,v in source.items() if k.upper() in ENV_KEYS}

def system_directory():
    if os.name!="nt":raise ValueError("Native manual terminal requires interactive Windows.")
    buffer=ctypes.create_unicode_buffer(32768)
    count=ctypes.windll.kernel32.GetSystemDirectoryW(buffer,len(buffer))
    if not 0<count<len(buffer):raise ValueError("Windows system directory unavailable.")
    return Path(buffer.value)

def shell_argv(system,kind):
    if not isinstance(kind,str) or kind not in SHELLS:raise ValueError("Choose PowerShell or CMD.")
    exe=Path(system).joinpath(*SHELLS[kind])
    if not exe.is_absolute() or not exe.is_file():raise ValueError("Windows shell not available.")
    return [str(exe),*ARGS[kind]]

def native_confirm(script,system,workspace,kind,env):
    if not script.is_file():raise ValueError("Native confirmation script unavailable.")
    argv=shell_argv(system,"powershell")+["-NonInteractive","-STA","-File",str(script)]
    confirmation_env=dict(env,UGIA_TERMINAL_WORKSPACE=str(workspace),UGIA_TERMINAL_SHELL=LABELS[kind])
    result=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=120,
                          shell=False,check=False,env=confirmation_env,cwd=str(system))
    if result.returncode==2:return False
    if result.returncode!=0:raise ValueError("Native terminal confirmation failed.")
    return True

class ManualTerminals:
    def __init__(self,script,system=system_directory,confirm=native_confirm,spawn=subprocess.Popen):
        self.script=Path(script)
        self.system=system
        self.confirm=confirm
        self.spawn=spawn
        self.lock=threading.Lock()
        self.windows={}
    def _prune(self):
        for ident,row in list(self.windows.items()):
            if row["process"].poll() is not None:del self.windows[ident]
    def _rows(self,workspace):
        return [{"id":ident,"shell":row["shell"],"label":LABELS[row["shell"]],"started":row["started"]}
                for ident,row in self.windows.items() if row["workspace"]==workspace]
    def status(self,workspace):
        with self.lock:
            self._prune()
            return {"supported":os.name=="nt","embedded":False,"manual_only":True,
                    "windows":self._rows(workspace),"limit":MAX_WINDOWS,"active_total":len(self.windows)}
    def launch(self,resolve,workspace_id,kind,consent=False):
        if consent is not True:raise ValueError("Explicit manual terminal consent required.")
        if not isinstance(kind,str) or kind not in SHELLS:raise ValueError("Choose PowerShell or CMD.")
        if not self.lock.acquire(blocking=False):raise ValueError("Another native terminal request is in progress.")
        try:
            self._prune()
            if len(self.windows)>=MAX_WINDOWS:raise ValueError("Close an existing native terminal first.")
            project=resolve(workspace_id)
            system=self.system()
            argv=shell_argv(system,kind)
            env=console_env(os.environ)
            if self.confirm(self.script,system,project,kind,env) is not True:return {"cancelled":True}
            if resolve(workspace_id)!=project:raise ValueError("Workspace changed during confirmation.")
            proc=self.spawn(argv,cwd=str(project),env=env,shell=False,
                            creationflags=getattr(subprocess,"CREATE_NEW_CONSOLE",0x10))
            ident=uuid.uuid4().hex
            self.windows[ident]={"process":proc,"workspace":project,"shell":kind,"started":int(time.time())}
            return {"cancelled":False,"id":ident,"label":LABELS[kind],"embedded":False,
                    "manual_only":True,"workspace":str(project)}
        finally:self.lock.release()
