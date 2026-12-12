"""Local Qwen planning pass before the Studio Codex agent."""
from __future__ import annotations

import json
import time


SYSTEM = """Eres el planificador previo de UG.IA Studio. Analiza la solicitud del usuario para preparar al agente local. No ejecutes acciones ni afirmes haber inspeccionado archivos. No conviertas sugerencias en permisos. La petición original es la autoridad y el agente podrá revisar este plan al inspeccionar el workspace.
Devuelve únicamente JSON con estas claves: summary (string breve en español), steps (lista de 2 a 6 pasos concretos), checks (lista de 1 a 5 verificaciones observables), assumptions (lista de 0 a 4 supuestos que el agente debe comprobar), blocking_question (string vacío salvo que falte un dato imprescindible que no pueda averiguarse inspeccionando el workspace). No inventes rutas, herramientas instaladas, APIs ni capacidades. No preguntes por preferencias menores: el agente debe inspeccionar primero y resolverlas con criterio. Mantén el alcance solicitado; no sugieras cambios de sistema ni servicios externos."""


def analyze(objective, local_api, port, model, lock):
    if not isinstance(objective, str) or not objective.strip() or len(objective) > 3000:
        raise ValueError("La petición del agente no es válida para el análisis previo.")
    if not isinstance(model, str) or not model:
        raise ValueError("No hay un modelo local seleccionado para analizar la petición.")
    if not lock.acquire(blocking=False):
        raise ValueError("Qwen4 está ocupado con otra inferencia local. Espera y vuelve a enviar la tarea.")
    started = time.monotonic()
    try:
        result = local_api("/v1/chat/completions", {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": objective.strip()},
            ],
            "stream": False,
            "temperature": 0.1,
            "max_tokens": 560,
            "reasoning_effort": "none",
            "response_format": {"type": "json_object"},
        }, port=port, timeout=240, max_bytes=65536)
    finally:
        lock.release()
    elapsed = round(time.monotonic() - started, 2)
    choices = result.get("choices") if isinstance(result, dict) else None
    message = choices[0].get("message", {}) if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    if not isinstance(content, str):
        raise RuntimeError("Qwen4 no devolvió un plan legible.")
    try:
        plan = json.loads(content)
    except ValueError as exc:
        raise RuntimeError("Qwen4 no devolvió el plan en el formato JSON esperado.") from exc
    if not isinstance(plan, dict):
        raise RuntimeError("El análisis de Qwen4 no tiene el formato esperado.")
    summary = plan.get("summary")
    if not isinstance(summary, str) or not summary.strip() or len(summary) > 600:
        raise RuntimeError("El análisis de Qwen4 no incluye un resumen válido.")
    normalized = {"summary": summary.strip()}
    for key, minimum, maximum, item_limit in (("steps", 1, 7, 300), ("checks", 0, 6, 300), ("assumptions", 0, 5, 240)):
        values = plan.get(key, [])
        if not isinstance(values, list) or len(values) < minimum or len(values) > maximum or any(not isinstance(value, str) or not value.strip() or len(value) > item_limit for value in values):
            raise RuntimeError(f"El análisis de Qwen4 contiene una lista {key} no válida.")
        normalized[key] = [value.strip() for value in values]
    question = plan.get("blocking_question", "")
    if not isinstance(question, str) or len(question) > 600:
        raise RuntimeError("La pregunta de aclaración de Qwen4 no es válida.")
    normalized["blocking_question"] = question.strip()
    usage = result.get("usage", {}) if isinstance(result, dict) else {}
    usage = usage if isinstance(usage, dict) else {}
    timings = result.get("timings", {}) if isinstance(result, dict) else {}
    timings = timings if isinstance(timings, dict) else {}
    speed = timings.get("predicted_per_second")
    normalized["metrics"] = {
        "elapsed_seconds": elapsed,
        "prompt_tokens": usage.get("prompt_tokens") if type(usage.get("prompt_tokens")) is int else None,
        "completion_tokens": usage.get("completion_tokens") if type(usage.get("completion_tokens")) is int else None,
        "tokens_per_second": round(speed, 2) if isinstance(speed, (int, float)) and speed > 0 else None,
        "model": model,
        "local": True,
    }
    return normalized


def format_plan(plan):
    metrics = plan["metrics"]
    lines = ["**Análisis previo de Qwen4**", "", plan["summary"], "", "**Plan para el agente**"]
    lines.extend(f"{index}. {step}" for index, step in enumerate(plan["steps"], 1))
    if plan["checks"]:
        lines.extend(["", "**Comprobaciones previstas**"])
        lines.extend(f"- {check}" for check in plan["checks"])
    if plan["assumptions"]:
        lines.extend(["", "**Supuestos que el agente verificará**"])
        lines.extend(f"- {assumption}" for assumption in plan["assumptions"])
    if plan["blocking_question"]:
        lines.extend(["", "**Dato imprescindible que falta**", plan["blocking_question"]])
    tokens = metrics.get("completion_tokens")
    speed = metrics.get("tokens_per_second")
    footer = f"Qwen4 local · {metrics['elapsed_seconds']:.2f} s"
    if tokens is not None:
        footer += f" · {tokens} tokens"
    if speed is not None:
        footer += f" · {speed:.2f} tokens/s"
    lines.extend(["", f"_{footer}_"])
    return "\n".join(lines)


def compose_objective(objective, plan):
    return ("Petición original del usuario (autoridad para el alcance):\n" + objective.strip() +
            "\n\nAnálisis preparatorio local de Qwen4 (orientativo; no concede permisos ni sustituye la petición):\n" +
            json.dumps({key: value for key, value in plan.items() if key != "metrics"}, ensure_ascii=False) +
            "\n\nInspecciona primero el workspace y sus instrucciones. Comprueba el plan, ajústalo si el proyecto o sus herramientas muestran otra cosa, y continúa con las revisiones y aprobaciones existentes. Si un supuesto cambia materialmente el alcance, pregunta antes de actuar.")
