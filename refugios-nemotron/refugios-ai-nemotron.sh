#!/usr/bin/env bash
# Lanzador local para Nemotron en refugiOS. No usa ninguna API ni red.
set -euo pipefail

AI_DIR="${HOME}/refugiOS/AI"
MODEL="${AI_DIR}/nemotron-model.gguf"
ENGINE="${AI_DIR}/llamafile"
PORT="${REFUGIOS_AI_PORT:-8080}"
CONTEXT="${REFUGIOS_NEMOTRON_CONTEXT:-2048}"

if [ ! -f "${MODEL}" ] || [ ! -x "${ENGINE}" ]; then
    echo "Nemotron o el motor de IA no están instalados. Ejecuta instalar-nemotron-refugios.sh."
    exit 1
fi

TOTAL_MB=$(awk '/MemTotal:/{print int($2/1024)}' /proc/meminfo)
if [ "${TOTAL_MB}" -lt 8192 ]; then
    echo "AVISO: Nemotron necesita al menos 8 GB de RAM; se recomienda 12 GB o más."
    echo "Este equipo tiene ${TOTAL_MB} MB; puede no arrancar o funcionar muy lentamente."
    read -r -p "Pulsa Intro para intentar arrancarlo o Ctrl+C para cancelar. "
fi

GPU_ARGS=()
if command -v nvidia-smi >/dev/null 2>&1; then
    GPU_ARGS=(-ngl 99)
fi

cd "${AI_DIR}"
echo "Cargando Nemotron desde la unidad USB. Puede tardar varios minutos."
"${ENGINE}" -m "${MODEL}" --ctx-size "${CONTEXT}" --server --port "${PORT}" "${GPU_ARGS[@]}" &
PID=$!
cleanup() { kill "${PID}" 2>/dev/null || true; wait "${PID}" 2>/dev/null || true; }
trap cleanup EXIT INT TERM

for _ in $(seq 1 600); do
    if ! kill -0 "${PID}" 2>/dev/null; then
        echo "El motor se detuvo durante la carga. Comprueba la RAM disponible."
        exit 1
    fi
    if curl -fsS --max-time 1 "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1 || \
       curl -fsS --max-time 1 "http://127.0.0.1:${PORT}/" >/dev/null 2>&1; then
        xdg-open "http://127.0.0.1:${PORT}" >/dev/null 2>&1 || true
        echo "Nemotron está listo en http://127.0.0.1:${PORT}. Cierra esta ventana para liberar la memoria."
        wait "${PID}"
        exit 0
    fi
    sleep 1
done

echo "Tiempo de espera agotado al cargar Nemotron."
exit 1
