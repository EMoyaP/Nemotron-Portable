"""One proposed text-file edit at a time; explicit user approval is mandatory."""
import difflib, hashlib, os, re, secrets, tempfile, threading, time
from pathlib import Path, PureWindowsPath
MAX_BYTES=64*1024
BLOCKED={"node_modules","venv","__pycache__","dist","build","vendor","credentials","secrets"}
SECRET=re.compile(r"(^|[._-])(secret[s]?|credential[s]?|password[s]?|token[s]?|private[_-]?key|id_rsa|id_ed25519)([._-]|$)",re.I)

def linked(path):
    return path.is_symlink() or bool(path.exists() and getattr(path.stat(follow_symlinks=False),"st_file_attributes",0)&0x400)
ALLOWED=set("txt md rst csv tsv json xml yaml yml py pyi js mjs cjs ts tsx jsx html css scss java kt kts c cc cpp cxx h hpp sql sh ps1 ini toml cs fs fsx csproj fsproj sln go mod sum rs swift dart php rb lua r scala vue svelte gradle properties proto graphql gql ex exs zig hs lock".split())
KNOWN_TEXT_NAMES={"Dockerfile","Makefile","Gemfile","Rakefile","Podfile","Procfile","LICENSE","README"}
def target(root, relative):
    if not isinstance(relative,str) or not relative or len(relative)>240:
        raise ValueError("Ruta no válida.")
    if "\\" in relative or ":" in relative or PureWindowsPath(relative).is_absolute() or relative.startswith("/"):
        raise ValueError("Usa una ruta relativa con /.")
    parts=relative.split("/")
    if any(not p or p.startswith(".") or p.endswith((" ",".")) or not re.fullmatch(r"[\w .()-]+",p) or PureWindowsPath(p).is_reserved() for p in parts):
        raise ValueError("Ruta no permitida.")
    if any(p.lower() in BLOCKED or SECRET.search(p) for p in parts):
        raise ValueError("Carpeta no permitida.")
    if Path(relative).suffix.lower().lstrip(".") not in ALLOWED and Path(relative).name not in KNOWN_TEXT_NAMES:
        raise ValueError("Solo se permiten archivos de texto y código.")
    root=Path(root).resolve()
    p=root
    for part in parts:
        p=p/part
        if linked(p): raise ValueError("No se permiten enlaces simbólicos ni puntos de reanálisis.")
    if not p.resolve().is_relative_to(root) or p.resolve()!=p:
        raise ValueError("La ruta sale del proyecto o usa un enlace.")
    return p

def snapshot(p):
    if not p.exists(): return None,""
    if not p.is_file() or p.stat(follow_symlinks=False).st_nlink!=1 or p.stat().st_size>MAX_BYTES: raise ValueError("Archivo no válido o mayor de 64 KiB.")
    raw=p.read_bytes()
    if len(raw)>MAX_BYTES: raise ValueError("Archivo demasiado grande.")
    try: content=raw.decode("utf-8")
    except UnicodeError: raise ValueError("El archivo debe ser UTF-8.") from None
    return hashlib.sha256(raw).hexdigest(),content

UNSPECIFIED=object()

class Plans:
    def __init__(self):
        self.lock=threading.Lock();self.pending={}
    def _prune(self):
        now=time.monotonic()
        self.pending={k:v for k,v in self.pending.items() if v["expires"]>now}
    def propose(self,root,relative,content,expected_path=None,expected_digest=UNSPECIFIED):
        if not isinstance(content,str) or "\x00" in content or len(content.encode("utf-8"))>MAX_BYTES:
            raise ValueError("Contenido de texto no válido o demasiado grande.")
        if expected_path and relative!=expected_path:
            raise ValueError("El modelo debe editar exactamente el archivo seleccionado.")
        p=target(root,relative);digest,old=snapshot(p)
        if expected_digest is not UNSPECIFIED and digest!=expected_digest:
            raise ValueError("El archivo cambió desde que se abrió; vuelve a cargarlo antes de editar.")
        if old==content and digest is not None: raise ValueError("No se ha propuesto ningún cambio.")
        diff="".join(difflib.unified_diff(old.splitlines(True),content.splitlines(True),fromfile="antes/"+relative,tofile="después/"+relative))
        token=secrets.token_urlsafe(32)
        with self.lock:
            self._prune()
            if len(self.pending)>=30: raise ValueError("Demasiadas propuestas pendientes.")
            self.pending[token]={"root":Path(root).resolve(),"relative":relative,"content":content,"digest":digest,"expires":time.monotonic()+600}
        return {"token":token,"path":relative,"diff":diff,"content":content,"operation":"crear" if digest is None else "modificar"}
    def cancel(self,token):
        with self.lock: self.pending.pop(token,None)
    def approve(self,root,token):
        with self.lock:
            self._prune();plan=self.pending.pop(token,None)
            if not plan or plan["root"]!=Path(root).resolve(): raise ValueError("Propuesta caducada o no válida.")
            p=target(root,plan["relative"]);digest,_=snapshot(p)
            if digest!=plan["digest"]: raise ValueError("El archivo cambió desde la vista previa; solicita otra propuesta.")
            p.parent.mkdir(parents=True,exist_ok=True)
            p=target(root,plan["relative"])
            fd,tmp=tempfile.mkstemp(prefix=".ugia-",dir=p.parent)
            try:
                with os.fdopen(fd,"wb") as f: f.write(plan["content"].encode("utf-8"))
                if snapshot(p)[0]!=plan["digest"]: raise ValueError("El archivo cambió; operación cancelada.")
                os.replace(tmp,p)
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
            return {"ok":True,"path":plan["relative"]}
