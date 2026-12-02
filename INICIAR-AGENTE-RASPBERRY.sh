#!/usr/bin/env bash
set -euo pipefail

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
export NEMOTRON_NO_BROWSER=1
if ! curl --silent --fail --output /dev/null --max-time 1 http://127.0.0.1:8080/health; then
  bash "$ROOT/config/iniciar-nemotron-raspberry.sh"
fi

if [[ ! -f "$ROOT/agent/agente_local.py" ]]; then
  echo "No se encontro el agente local en $ROOT/agent." >&2
  exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo "Se necesita Python 3 para el agente." >&2
  exit 1
fi

mkdir -p "$ROOT/workspace"
if ! curl --silent --output /dev/null --max-time 1 http://127.0.0.1:8090/; then
  python3 "$ROOT/agent/agente_local.py" --workspace "$ROOT/workspace" --port 8090 >/tmp/nemotron-agent.log 2>&1 &
  for _ in $(seq 1 30); do
    if curl --silent --output /dev/null --max-time 1 http://127.0.0.1:8090/; then break; fi
    sleep 1
  done
fi

if ! curl --silent --output /dev/null --max-time 1 http://127.0.0.1:8090/; then
  echo "El agente no respondio en 30 segundos. Revisa /tmp/nemotron-agent.log" >&2
  exit 1
fi
if command -v xdg-open >/dev/null 2>&1; then xdg-open http://127.0.0.1:8090/ >/dev/null 2>&1 || true; fi
echo "Agente local abierto en http://127.0.0.1:8090"
