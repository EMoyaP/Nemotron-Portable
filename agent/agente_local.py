#!/usr/bin/env python3
"""Agente local con confirmacion humana para llama.cpp.

No usa dependencias externas. El modelo puede inspeccionar rutas en modo lectura,
pero solo puede escribir o ejecutar dentro del directorio de trabajo elegido; el
navegador debe confirmar las acciones una a una.
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 256 * 1024
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_REQUEST_BYTES = 12 * 1024 * 1024
MAX_ACTIONS = 3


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

    def resolve_read_path(self, path_value: str) -> Path:
        """Permite inspección de solo lectura en cualquier ruta del anfitrión."""
        if not isinstance(path_value, str) or not path_value.strip():
            raise ValueError("Indica una ruta para lectura.")
        raw = Path(path_value).expanduser()
        return raw.resolve() if raw.is_absolute() else (self.workspace / raw).resolve()

    def set_workspace(self, path_value: str) -> str:
        candidate = Path(path_value).expanduser().resolve()
        if not candidate.is_dir():
            raise ValueError("La carpeta de trabajo debe existir y ser una carpeta.")
        self.workspace = candidate
        return str(self.workspace)

    def upload(self, filename: str, mime_type: str, encoded: str) -> dict[str, Any]:
        if not isinstance(filename, str) or not filename.strip():
            raise ValueError("El archivo necesita un nombre.")
        if not isinstance(encoded, str):
            raise ValueError("El contenido del archivo no es válido.")
        try:
            data = base64.b64decode(encoded, validate=True)
        except ValueError as exc:
            raise ValueError("El archivo adjunto no está codificado correctamente.") from exc
        if not data or len(data) > MAX_UPLOAD_BYTES:
            raise ValueError(f"El archivo debe ocupar entre 1 byte y {MAX_UPLOAD_BYTES} bytes.")
        safe_name = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(filename).name)[:120] or "archivo"
        upload_dir = self.workspace / ".uploads"
        upload_dir.mkdir(exist_ok=True)
        destination = upload_dir / f"{uuid.uuid4().hex[:10]}-{safe_name}"
        destination.write_bytes(data)
        detected_type = mime_type if isinstance(mime_type, str) and mime_type else (mimetypes.guess_type(safe_name)[0] or "application/octet-stream")
        return {"ok": True, "path": destination.relative_to(self.workspace).as_posix(), "bytes": len(data), "mime_type": detected_type, "image": detected_type.startswith("image/")}

    def describe_action(self, action: dict[str, Any]) -> dict[str, Any]:
        tool = action.get("tool")
        args = action.get("args")
        reason = action.get("reason", "")
        if tool not in {"list_files", "read_file", "storage_info", "write_file", "mkdir"}:
            raise ValueError("Herramienta no permitida.")
        if not isinstance(args, dict):
            raise ValueError("Los argumentos deben ser un objeto JSON.")
        normalized_args = dict(args)
        # El modelo tiende a llamar "workspace/" a la raíz, pero ya está
        # aislado ahí: aceptar esa forma sin crear una carpeta anidada.
        if tool in {"write_file", "mkdir"} and isinstance(normalized_args.get("path"), str):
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
            base = self.resolve_read_path(args.get("path", "."))
            if not base.exists():
                raise ValueError("La carpeta solicitada no existe.")
            if not base.is_dir():
                raise ValueError("La ruta solicitada no es una carpeta.")
            depth = args.get("depth", 2)
            if not isinstance(depth, int) or depth < 0 or depth > 4:
                raise ValueError("depth debe estar entre 0 y 4.")
            entries: list[dict[str, Any]] = []
            for root, directories, files in os.walk(base, topdown=True, onerror=lambda _error: None):
                current = Path(root)
                relative_depth = len(current.relative_to(base).parts)
                if relative_depth >= depth:
                    directories[:] = []
                for name, kind in [(name, "dir") for name in directories] + [(name, "file") for name in files]:
                    if len(entries) >= 200:
                        return {"ok": True, "tool": tool, "entries": entries, "truncated": True}
                    entry = current / name
                    try:
                        entries.append({"path": str(entry), "type": kind, "bytes": entry.stat().st_size if kind == "file" else None})
                    except OSError:
                        continue
            return {"ok": True, "tool": tool, "entries": entries}

        if tool == "read_file":
            file_path = self.resolve_read_path(args.get("path", ""))
            if not file_path.is_file():
                raise ValueError("El archivo no existe o no es un archivo normal.")
            if file_path.stat().st_size > MAX_FILE_BYTES:
                raise ValueError(f"El archivo supera el límite de {MAX_FILE_BYTES} bytes.")
            try:
                content = file_path.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError("Solo se pueden leer archivos de texto UTF-8.") from exc
            return {"ok": True, "tool": tool, "path": str(file_path), "content": content}

        if tool == "storage_info":
            volumes: list[dict[str, Any]] = []
            roots = [Path("/")]
            if os.name == "nt":
                roots = [Path(f"{letter}:\\") for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if Path(f"{letter}:\\").exists()]
            for root in roots:
                try:
                    usage = shutil.disk_usage(root)
                    volumes.append({"path": str(root), "total_bytes": usage.total, "used_bytes": usage.used, "free_bytes": usage.free})
                except OSError:
                    continue
            return {"ok": True, "tool": tool, "volumes": volumes}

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

    def model_reply(self, history: list[dict[str, Any]]) -> dict[str, Any]:
        system = f"Eres {self.agent_name}. Puedes inspeccionar el equipo SOLO EN MODO LECTURA y crear o editar archivos solo dentro de workspace/ ({self.workspace}).\n" + """Nunca afirmes haber ejecutado una acción: únicamente puedes proponerla. Las acciones se
mostrarán al usuario y requerirán confirmación explícita. No solicites ni incluyas rutas
fuera de workspace/ para write_file o mkdir. list_files, read_file y storage_info son solo lectura y sí pueden usar rutas absolutas del equipo.
Herramientas posibles: list_files {path,depth}, read_file {path}, storage_info {}, write_file {path,content},
mkdir {path}.
Las imágenes adjuntas por el usuario ya se incluyen en el mensaje para análisis visual; los demás archivos adjuntos se guardan en workspace/.uploads y puedes pedir leerlos.
Responde ESTRICTAMENTE con JSON: {"reply":"texto para el usuario","actions":[{"tool":"...","args":{},"reason":"..."}]}.
Las rutas de escritura son relativas a la raíz ya aislada; para listar su raíz usa ".", nunca "workspace/".
Incluye como máximo tres acciones necesarias. Si no hace falta una acción, actions debe ser []."""
        cleaned: list[dict[str, Any]] = []
        for item in history[-16:]:
            if isinstance(item, dict) and item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str):
                content: Any = item["content"][:12000]
                attachments = item.get("attachments", [])
                if item["role"] == "user" and isinstance(attachments, list):
                    image_parts: list[dict[str, Any]] = []
                    for attachment in attachments[:4]:
                        if not isinstance(attachment, dict) or not isinstance(attachment.get("path"), str):
                            continue
                        mime_type = attachment.get("mime_type", "")
                        if not isinstance(mime_type, str) or not mime_type.startswith("image/"):
                            continue
                        image_path = self.resolve_workspace_path(attachment["path"])
                        if not image_path.is_file() or image_path.stat().st_size > MAX_UPLOAD_BYTES:
                            continue
                        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
                        image_parts.append({"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{encoded}"}})
                    if image_parts:
                        content = [{"type": "text", "text": content}, *image_parts]
                cleaned.append({"role": item["role"], "content": content})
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
                if length <= 0 or length > MAX_REQUEST_BYTES:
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
                if self.path == "/api/workspace":
                    path_value = body.get("path")
                    if not isinstance(path_value, str):
                        raise ValueError("Indica la carpeta de trabajo.")
                    as_json_response(self, HTTPStatus.OK, {"ok": True, "workspace": agent.set_workspace(path_value)})
                    return
                if self.path == "/api/upload":
                    as_json_response(self, HTTPStatus.OK, agent.upload(body.get("filename", ""), body.get("mime_type", ""), body.get("data_base64", "")))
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
