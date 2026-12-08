"""Minimal MCP stdio client, handshake-era (2025-11-25 and earlier).
A server is executable code with host-user permissions: not an OS sandbox.
Never starts an imported server until a user explicitly approves the launch.
"""
import json,os,queue,re,secrets,shutil,subprocess,threading,time,hashlib
from pathlib import Path
from claude_compat import config
MAX_LINE=1024*1024
VERSIONS={"2025-11-25","2025-06-18","2025-03-26","2024-11-05"}
class MCPError(ValueError): pass

def resolve_env(value):
    if not isinstance(value,str): raise MCPError("Variables MCP deben ser texto.")
    def sub(match):
        key=match[1]
        if key not in os.environ: raise MCPError("Variable de entorno ausente: "+key)
        return os.environ[key]
    return re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}",sub,value)

def verify_pin(path,expected):
    if not isinstance(expected,str) or not re.fullmatch(r"[a-fA-F0-9]{64}",expected):
        raise MCPError("Invalid executable SHA-256.")
    with Path(path).open("rb") as stream:
        actual=hashlib.file_digest(stream,"sha256").hexdigest()
    if actual!=expected.lower():raise MCPError("MCP executable hash mismatch.")

def definition(project,name):
    cfg=config(project).get(name)
    if not cfg or cfg.get("type","stdio")!="stdio": raise MCPError("Solo servidores stdio en esta versión.")
    command=cfg.get("command");args=cfg.get("args",[]);env=cfg.get("env",{})
    if not isinstance(command,str) or not command or not isinstance(args,list) or len(args)>100 or not all(isinstance(a,str) for a in args) or not isinstance(env,dict): raise MCPError("Configuración stdio inválida.")
    resolved=shutil.which(resolve_env(command))
    if not resolved: raise MCPError("Ejecutable no instalado: "+command)
    exe=Path(resolved).resolve()
    if os.name=="nt" and exe.suffix.lower() not in (".exe",".com"): raise MCPError("Usa un ejecutable .exe (por ejemplo node.exe con script JS), no .cmd ni .bat.")
    pin=cfg.get("ugia_sha256")
    if pin is not None:verify_pin(exe,pin)
    inherited={k:v for k,v in os.environ.items() if k.upper() in {"PATH","SYSTEMROOT","WINDIR","TEMP","TMP","HOME","USERPROFILE","APPDATA","LOCALAPPDATA","LANG","LC_ALL","PATHEXT","COMSPEC","SYSTEMDRIVE","PROGRAMFILES","PROGRAMFILES(X86)"}}
    for key,value in env.items():
        if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",key): raise MCPError("Nombre de variable inválido.")
        inherited[key]=resolve_env(value)
    return {"argv":[str(exe),*[resolve_env(a) for a in args]],"cwd":str(project),"env":inherited,"raw_args":args,"env_names":sorted(env),"pin":pin}

class Client:
    def __init__(self, spec, timeout=60):
        self.spec=spec;self.timeout=timeout;self.seq=0;self.q=queue.Queue(maxsize=32);self.p=None
    def __enter__(self):
        try:
            self.p=subprocess.Popen(self.spec["argv"],cwd=self.spec["cwd"],env=self.spec["env"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,shell=False)
            threading.Thread(target=self.reader,daemon=True).start()
            result=self.request("initialize",{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"UGIA Studio","version":"0.4.0"}})
            if result.get("protocolVersion") not in VERSIONS: raise MCPError("Versión MCP no compatible.")
            self.notify("notifications/initialized",{})
            return self
        except BaseException:
            self.close()
            raise
    def reader(self):
        try:
            while True:
                line=self.p.stdout.readline(MAX_LINE+1)
                if not line: self.q.put(None,timeout=1);return
                if len(line)>MAX_LINE: self.q.put(None,timeout=1);return
                try: value=json.loads(line)
                except (ValueError,UnicodeError): continue
                self.q.put(value,timeout=1)
        except Exception: return
    def send(self,value):
        try:self.p.stdin.write(json.dumps(value,ensure_ascii=False).encode("utf-8")+b"\n");self.p.stdin.flush()
        except (BrokenPipeError,OSError): raise MCPError("Servidor MCP cerrado.") from None
    def notify(self,method,params):self.send({"jsonrpc":"2.0","method":method,"params":params})
    def request(self,method,params):
        self.seq+=1;idx=self.seq
        self.send({"jsonrpc":"2.0","id":idx,"method":method,"params":params})
        deadline=time.monotonic()+self.timeout
        while True:
            left=deadline-time.monotonic()
            if left<=0:raise MCPError("Tiempo de espera MCP agotado.")
            try:r=self.q.get(timeout=left)
            except queue.Empty:raise MCPError("Tiempo de espera MCP agotado.") from None
            if r is None:raise MCPError("Servidor MCP cerrado o mensaje demasiado grande.")
            if not isinstance(r,dict):continue
            if "method" in r and "id" in r:
                self.send({"jsonrpc":"2.0","id":r["id"],"error":{"code":-32601,"message":"Client request not supported"}});continue
            if r.get("id")!=idx:continue
            if "error" in r:raise MCPError("El servidor MCP devolvió un error; consulta su configuración.")
            if not isinstance(r.get("result"),dict):raise MCPError("Respuesta MCP inválida.")
            return r["result"]
    def tools(self):
        tools=[];cursor=None
        for _ in range(10):
            r=self.request("tools/list",{"cursor":cursor} if cursor else {})
            items=r.get("tools",[])
            if not isinstance(items,list):raise MCPError("Catálogo MCP inválido.")
            for t in items:
                if isinstance(t,dict) and isinstance(t.get("name"),str) and isinstance(t.get("inputSchema"),dict):
                    tools.append({"name":t["name"],"description":str(t.get("description",""))[:3000],"inputSchema":t["inputSchema"]})
                    if len(tools)>=100:return tools
            cursor=r.get("nextCursor")
            if not cursor:return tools
        return tools
    def call(self,name,args):return self.request("tools/call",{"name":name,"arguments":args})
    def close(self):
        if self.p is None:return
        try:
            if self.p.stdin:self.p.stdin.close()
            self.p.wait(timeout=2)
        except Exception:
            self.p.terminate()
            try:self.p.wait(timeout=2)
            except subprocess.TimeoutExpired:self.p.kill();self.p.wait()
        finally:
            if self.p.stdout:self.p.stdout.close()
    def __exit__(self,*args):self.close()

class Approvals:
    def __init__(self):self.pending={};self.lock=threading.Lock()
    def prepare(self,project,server,operation,tool=None,args=None):
        if operation not in ("list","call"):raise MCPError("Operación MCP inválida.")
        if operation=="call" and (not isinstance(tool,str) or not tool or not isinstance(args,dict) or len(json.dumps(args))>40000):raise MCPError("Herramienta o argumentos inválidos.")
        spec=definition(project,server);token=secrets.token_urlsafe(24)
        with self.lock:
            self.pending={k:v for k,v in self.pending.items() if v[0]>time.monotonic()}
            if len(self.pending)>=30:raise MCPError("Demasiadas solicitudes pendientes.")
            self.pending[token]=(time.monotonic()+300,spec,operation,tool,args)
        return {"token":token,"operation":operation,"server":server,"command":spec["argv"][0],"configured_args":spec["raw_args"],"executable_sha256":spec.get("pin"),"environment_names":spec["env_names"],"cwd":spec["cwd"],"tool":tool,"arguments":args,"warning":"El servidor es un programa con los permisos de tu usuario; puede acceder a archivos, red y credenciales configuradas. No es un sandbox."}
    def approve(self,token):
        if not isinstance(token,str):raise MCPError("Confirmación inválida.")
        with self.lock:item=self.pending.pop(token,None)
        if not item or item[0]<time.monotonic():raise MCPError("Confirmación caducada o ya utilizada.")
        _,spec,operation,tool,args=item
        if spec.get("pin") is not None:verify_pin(spec["argv"][0],spec["pin"])
        with Client(spec) as client:
            tools=client.tools()
            if operation=="list":return {"tools":tools}
            if tool not in {t["name"] for t in tools}:raise MCPError("Herramienta no anunciada por el servidor.")
            return {"result":client.call(tool,args)}
