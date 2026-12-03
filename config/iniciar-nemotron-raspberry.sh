#!/usr/bin/env bash
set -euo pipefail

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
MODEL="$ROOT/model/Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf"
SOURCE_RUNTIME="$(find "$ROOT/runtime/raspberry-pi-arm64" -mindepth 1 -maxdepth 1 -type d -name 'llama-b*' -print | sort | tail -n 1)"
RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}/nemotron-$(basename "$SOURCE_RUNTIME")"
CONTEXT_SIZE="${NEMOTRON_CONTEXT:-4096}"

if [[ ! -f "$MODEL" || -z "$SOURCE_RUNTIME" ]]; then
  echo "No se encontro el modelo o el runtime ARM64 en el USB." >&2
  exit 1
fi

rm -rf -- "$RUNTIME_DIR"
mkdir -p -- "$RUNTIME_DIR"
cp -a -- "$SOURCE_RUNTIME/." "$RUNTIME_DIR/"
chmod +x "$RUNTIME_DIR"/llama-* "$RUNTIME_DIR"/llama "$RUNTIME_DIR"/ggml-rpc-server
for lib in ggml ggml-base mtmd llama llama-common; do
  versioned="$(find "$RUNTIME_DIR" -maxdepth 1 -name "lib${lib}.so.*.*.*" -print -quit)"
  if [[ -n "$versioned" ]]; then
    name="$(basename "$versioned")"
    ln -sf "$name" "$RUNTIME_DIR/lib${lib}.so"
    ln -sf "$name" "$RUNTIME_DIR/lib${lib}.so.1"
  fi
done

export LD_LIBRARY_PATH="$RUNTIME_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
echo "Iniciando Nemotron en http://127.0.0.1:8080"
echo "Contexto seleccionado: $CONTEXT_SIZE tokens."
"$RUNTIME_DIR/llama-server" -m "$MODEL" --host 127.0.0.1 --port 8080 -c "$CONTEXT_SIZE" --jinja &
SERVER_PID=$!
for _ in $(seq 1 60); do
  if curl --silent --fail --output /dev/null --max-time 1 http://127.0.0.1:8080/health; then
    if [[ "${NEMOTRON_NO_BROWSER:-}" == "1" ]]; then echo "Servidor local disponible en http://127.0.0.1:8080"; exit 0; fi
    if command -v python3 >/dev/null 2>&1; then
      status=0
      UGIA_LLM_PORT=8080 UGIA_MODEL=Nemotron python3 "$ROOT/chat/app.py" || status=$?
      kill "$SERVER_PID" 2>/dev/null || true
      wait "$SERVER_PID" 2>/dev/null || true
      exit "$status"
    fi
    if command -v xdg-open >/dev/null 2>&1; then xdg-open http://127.0.0.1:8080/ >/dev/null 2>&1 || true; fi
    wait "$SERVER_PID"
    exit $?
  fi
  sleep 1
done
echo "El servidor no respondio en 60 segundos." >&2
kill "$SERVER_PID" 2>/dev/null || true
exit 1
