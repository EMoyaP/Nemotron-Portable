#!/usr/bin/env python3
"""Agente local con confirmacion humana para llama.cpp.

No usa dependencias externas. El modelo solo puede proponer acciones dentro de
un directorio de trabajo aislado; el navegador debe confirmarlas una a una.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 256 * 1024
MAX_OUTPUT_BYTES = 96 * 1024
MAX_ACTIONS = 3
SAFE_COMMANDS = {
    "python", "python3", "py", "git", "node", "npm", "npx", "rg",
    "find", "ls", "pwd", "echo", "type", "cargo", "go",
}


def as_json_response(handler: BaseHTTPRequestHandler, status: int, data: Any) -> None:
    payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(payload)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(payload)


class LocalAgent:
    def __init__(self, workspace: Path, model_url: str, agent_name: str) -> None:
        self.workspace = workspace.resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.model_url = model_url.rstrip("/")
        self.agent_name = agent_name

    def resolve_workspace_path(self, relative_path: str) -> Path:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise ValueError("Indica una ruta dentro del espacio de trabajo.")
        candidate = (self.workspace / relative_path).resolve()
        try:
            candidate.relative_to(self.workspace)
        except ValueError as exc:
            raise ValueError("La ruta debe permanecer dentro de workspace/.") from exc
        return candidate

    def describe_action(self, action: dict[str, Any]) -> dict[str, Any]:
        tool = action.get("tool")
        args = action.get("args")
        reason = action.get("reason", "")
        if tool not in {"list_files", "read_file", "write_file", "mkdir", "run_command"}:
            raise ValueError("Herramienta no permitida.")
        if not isinstance(args, dict):
            raise ValueError("Los argumentos deben ser un objeto JSON.")
        normalized_args = dict(args)
        # El modelo tiende a llamar "workspace/" a la raíz, pero ya está
        # aislado ahí: aceptar esa forma sin crear una carpeta anidada.
        if tool in {"list_files", "read_file", "write_file", "mkdir"} and isinstance(normalized_args.get("path"), str):
            path = normalized_args["path"].replace("\\", "/")
            if path == "workspace":
                normalized_args["path"] = "."
            elif path.startswith("workspace/"):
                normalized_args["path"] = path[len("workspace/"):]
        return {"tool": tool, "args": normalized_args, "reason": str(reason)[:500]}

    def execute(self, action: dict[str, Any]) -> dict[str, Any]:
        action = self.describe_action(action)
        tool, args = action["tool"], action["args"]

        if tool == "list_files":
            base = self.resolve_workspace_path(args.get("path", "."))
            if not base.exists():
                raise ValueError("La carpeta solicitada no existe.")
            if not base.is_dir():
                raise ValueError("La ruta solicitada no es una carpeta.")
            entries: list[dict[str, Any]] = []
            for entry in sorted(base.rglob("*"), key=lambda item: str(item).lower()):
                if len(entries) >= 200:
                    entries.append({"truncated": True})
                    break
                try:
                    relative = entry.relative_to(self.workspace).as_posix()
                    entries.append({"path": relative, "type": "dir" if entry.is_dir() else "file", "bytes": entry.stat().st_size if entry.is_file() else None})
                except OSError:
                    continue
            return {"ok": True, "tool": tool, "entries": entries}

        if tool == "read_file":
            file_path = self.resolve_workspace_path(args.get("path", ""))
            if not file_path.is_file():
                raise ValueError("El archivo no existe o no es un archivo normal.")
            if file_path.stat().st_size > MAX_FILE_BYTES:
                raise ValueError(f"El archivo supera el límite de {MAX_FILE_BYTES} bytes.")
            try:
                content = file_path.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError("Solo se pueden leer archivos de texto UTF-8.") from exc
            return {"ok": True, "tool": tool, "path": file_path.relative_to(self.workspace).as_posix(), "content": content}

        if tool == "write_file":
            file_path = self.resolve_workspace_path(args.get("path", ""))
            content = args.get("content")
            if not isinstance(content, str):
                raise ValueError("content debe ser texto.")
            encoded = content.encode("utf-8")
            if len(encoded) > MAX_FILE_BYTES:
                raise ValueError(f"El contenido supera el límite de {MAX_FILE_BYTES} bytes.")
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8", newline="\n")
            return {"ok": True, "tool": tool, "path": file_path.relative_to(self.workspace).as_posix(), "bytes": len(encoded)}

        if tool == "mkdir":
            directory = self.resolve_workspace_path(args.get("path", ""))
            directory.mkdir(parents=True, exist_ok=True)
            return {"ok": True, "tool": tool, "path": directory.relative_to(self.workspace).as_posix()}

        command = args.get("command")
        if not isinstance(command, list) or not command or not all(isinstance(part, str) and part for part in command):
            raise ValueError("run_command requiere command como una lista de argumentos, no una cadena de shell.")
        executable = Path(command[0]).name.lower().removesuffix(".exe")
        if executable not in SAFE_COMMANDS:
            raise ValueError("Ese ejecutable no está permitido. Usa una herramienta de archivos o uno de los comandos de desarrollo autorizados.")
        timeout = args.get("timeout_seconds", 45)
        if not isinstance(timeout, int) or timeout < 1 or timeout > 60:
            raise ValueError("timeout_seconds debe estar entre 1 y 60.")
        try:
            completed = subprocess.run(
                command,
                cwd=self.workspace,
                shell=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env={**os.environ, "NEMOTRON_AGENT_WORKSPACE": str(self.workspace)},
            )
            output = (completed.stdout + completed.stderr)[:MAX_OUTPUT_BYTES]
            return {"ok": completed.returncode == 0, "tool": tool, "command": command, "exit_code": completed.returncode, "output": output}
        except subprocess.TimeoutExpired as exc:
            output = ((exc.stdout or "") + (exc.stderr or ""))[:MAX_OUTPUT_BYTES]
            return {"ok": False, "tool": tool, "command": command, "exit_code": None, "output": output, "error": "El comando superó el límite de tiempo."}

    def model_reply(self, history: list[dict[str, str]]) -> dict[str, Any]:
        system = f"Eres {self.agent_name}. Ayudas a trabajar SOLO dentro de workspace/.\n" + """Nunca afirmes haber ejecutado una acción: únicamente puedes proponerla. Las acciones se
mostrarán al usuario y requerirán confirmación explícita. No solicites ni incluyas rutas
fuera de workspace/ y no uses shell, red, instalaciones, privilegios, ni comandos destructivos.
Herramientas posibles: list_files {path}, read_file {path}, write_file {path,content},
mkdir {path}, run_command {command:[programa,arg...],timeout_seconds}. run_command acepta
solo python/python3/py, git, node/npm/npx, rg/find/ls/pwd/echo/type, cargo o go.
Responde ESTRICTAMENTE con JSON: {"reply":"texto para el usuario","actions":[{"tool":"...","args":{},"reason":"..."}]}.
Las rutas de las acciones son relativas a la raíz ya aislada; para listar su raíz usa ".", nunca "workspace/".
Incluye como máximo tres acciones necesarias. Si no hace falta una acción, actions debe ser []."""
        cleaned: list[dict[str, str]] = []
        for item in history[-16:]:
            if isinstance(item, dict) and item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str):
                cleaned.append({"role": item["role"], "content": item["content"][:12000]})
        if not cleaned or cleaned[-1]["role"] != "user":
            raise ValueError("Falta un mensaje del usuario para el modelo.")
        payload = {
            "messages": [{"role": "system", "content": system}, *cleaned],
            "temperature": 0.2,
            "max_tokens": 1200,
            "stream": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        request = urllib.request.Request(
            f"{self.model_url}/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                response_data = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(f"No se puede contactar con el modelo local: {exc.reason}") from exc
        content = response_data.get("choices", [{}])[0].get("message", {}).get("content", "")
        if not isinstance(content, str):
            raise RuntimeError("El modelo devolvió una respuesta no válida.")
        parsed = parse_model_json(content)
        actions = parsed.get("actions", [])
        if not isinstance(actions, list):
            actions = []
        safe_actions = []
        for action in actions[:MAX_ACTIONS]:
            try:
                safe_actions.append(self.describe_action(action))
            except (TypeError, ValueError):
                continue
        return {"reply": str(parsed.get("reply", content))[:12000], "actions": safe_actions}


def parse_model_json(content: str) -> dict[str, Any]:
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", stripped, flags=re.IGNORECASE)
    try:
        value = json.loads(stripped)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", stripped, flags=re.DOTALL)
        if match:
            try:
                value = json.loads(match.group(0))
                if isinstance(value, dict):
                    return value
            except json.JSONDecodeError:
                pass
    return {"reply": content, "actions": []}


def make_handler(agent: LocalAgent, html_path: Path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *_args: Any) -> None:
            return

        def do_GET(self) -> None:
            if self.path in {"/", "/index.html"}:
                try:
                    content = html_path.read_bytes()
                except OSError:
                    self.send_error(HTTPStatus.NOT_FOUND, "No se encontró la interfaz del agente.")
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(content)
                return
            if self.path == "/api/status":
                as_json_response(self, HTTPStatus.OK, {"ok": True, "workspace": str(agent.workspace), "model_url": agent.model_url, "agent_name": agent.agent_name})
                return
            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 1024 * 1024:
                    raise ValueError("Solicitud inválida o demasiado grande.")
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("El cuerpo debe ser JSON.")
                if self.path == "/api/chat":
                    history = body.get("history")
                    if not isinstance(history, list):
                        raise ValueError("history debe ser una lista.")
                    as_json_response(self, HTTPStatus.OK, agent.model_reply(history))
                    return
                if self.path == "/api/confirm":
                    action = body.get("action")
                    if not isinstance(action, dict):
                        raise ValueError("Falta una acción para confirmar.")
                    result = agent.execute(action)
                    as_json_response(self, HTTPStatus.OK, result)
                    return
                self.send_error(HTTPStatus.NOT_FOUND)
            except (ValueError, RuntimeError) as exc:
                as_json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            except Exception as exc:  # no revelar trazas al navegador local
                as_json_response(self, HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": f"Error interno: {exc}"})

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description="Agente local confirmado para Nemotron")
    parser.add_argument("--workspace", required=True, help="Carpeta aislada que el agente puede gestionar")
    parser.add_argument("--model-url", default="http://127.0.0.1:8080")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--agent-name", default="Nemotron Agente Local")
    args = parser.parse_args()
    workspace = Path(args.workspace)
    html_path = Path(__file__).with_name("index.html")
    agent = LocalAgent(workspace, args.model_url, args.agent_name)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(agent, html_path))
    print(f"{agent.agent_name}: http://127.0.0.1:{args.port}")
    print(f"Espacio de trabajo aislado: {agent.workspace}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
