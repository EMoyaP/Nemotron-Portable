"""Run an explicitly approved project command with bounded time and output."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import threading
import time

MAX_ARGS = 32
MAX_ARG_CHARS = 2048
MAX_OUTPUT = 8000
MAX_SECONDS = 300
SHELL_META = set('&|<>^()%!\r\n\x00')


def prepare(project, argv):
    if not isinstance(argv, list) or not 1 <= len(argv) <= MAX_ARGS:
        raise ValueError("El comando debe incluir entre 1 y 32 argumentos separados.")
    if any(not isinstance(x, str) or not x or len(x) > MAX_ARG_CHARS or "\x00" in x for x in argv):
        raise ValueError("Argumentos de comando inválidos.")
    if sum(map(len, argv)) > 8192:
        raise ValueError("El comando supera el límite de tamaño.")
    name = argv[0]
    npx = os.name == "nt" and Path(name).name.casefold() in {"npx", "npx.cmd"}
    executable = shutil.which("npx.cmd" if npx else name)
    if not executable:
        raise ValueError("No se encuentra el ejecutable solicitado.")
    path = Path(executable).resolve()
    if npx:
        if path.suffix.casefold() != ".cmd":
            raise ValueError("La ruta de npx no es el lanzador npx.cmd esperado.")
        if any(any(c in SHELL_META for c in value) for value in argv[1:]):
            raise ValueError("npx no acepta metacaracteres de consola en argumentos.")
    elif os.name == "nt" and path.suffix.casefold() not in {".exe", ".com"}:
        raise ValueError("Solo se admiten ejecutables directos y npx.cmd; no scripts de consola arbitrarios.")
    if not path.is_file():
        raise ValueError("El ejecutable no es un archivo disponible.")
    warning = "npx descargará o usará en caché y ejecutará el paquete indicado con los permisos de tu usuario; revisa nombre, argumentos y salida antes de aprobar. En modern-web-guidance se desactiva la telemetría anónima (DISABLE_TELEMETRY=1)." if npx else "Se ejecutará con los permisos de tu usuario dentro del workspace seleccionado."
    return {"token": secrets.token_urlsafe(24), "argv": list(argv), "executable": str(path),
            "cwd": str(Path(project).resolve()), "npx": npx, "warning": warning,
            "timeout_seconds": MAX_SECONDS}


class _Tail:
    def __init__(self, stream):
        self.stream = stream
        self.data = bytearray()

    def read(self):
        while True:
            chunk = self.stream.read(2048)
            if not chunk:
                return
            self.data.extend(chunk)
            if len(self.data) > MAX_OUTPUT:
                del self.data[:-MAX_OUTPUT]


def execute(project, review):
    fresh = prepare(project, review.get("argv"))
    for key in ("executable", "cwd", "npx", "timeout_seconds"):
        if fresh[key] != review.get(key):
            raise ValueError("El comando o su ejecutable cambió; prepara una nueva aprobación.")
    if time.monotonic() > review.get("expires", float("inf")):
        raise ValueError("La aprobación del comando caducó; prepara otra.")
    argv = list(review["argv"])
    if review["npx"]:
        command = subprocess.list2cmdline(["call", review["executable"], *argv[1:]])
        command_exe = os.environ.get("COMSPEC", "cmd.exe")
        command_argv = [command_exe, "/d", "/c", command]
    else:
        command_argv = [review["executable"], *argv[1:]]
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
    child_env = None
    if review["npx"] and any("modern-web-guidance" in value.casefold() for value in argv[1:]):
        child_env = os.environ.copy()
        child_env["DISABLE_TELEMETRY"] = "1"
    try:
        proc = subprocess.Popen(command_argv, cwd=review["cwd"], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                shell=False, creationflags=flags, env=child_env)
    except OSError as exc:
        raise ValueError("No se pudo iniciar el comando: " + str(exc)[:240]) from None
    out, err = _Tail(proc.stdout), _Tail(proc.stderr)
    readers = [threading.Thread(target=stream.read, daemon=True) for stream in (out, err)]
    for thread in readers:
        thread.start()
    start = time.monotonic()
    timed_out = False
    try:
        proc.wait(timeout=MAX_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    for thread in readers:
        thread.join(timeout=2)
    return {"argv": argv, "cwd": review["cwd"], "exit_code": proc.returncode,
            "timed_out": timed_out, "elapsed_seconds": round(time.monotonic() - start, 3),
            "stdout": bytes(out.data).decode("utf-8", "replace"),
            "stderr": bytes(err.data).decode("utf-8", "replace"),
            "output_truncated": any(len(x.data) >= MAX_OUTPUT for x in (out, err)),
            "network_note": review["warning"]}
