#!/usr/bin/env bash
# Instala NVIDIA Nemotron 3.5 Bolt E4B Q4_K_M como la única IA de refugiOS.
# Debe ejecutarse dentro de refugiOS, después del primer arranque y con red.
set -euo pipefail

BASE_DIR="${HOME}/refugiOS"
AI_DIR="${BASE_DIR}/AI"
VERSIONS_DIR="${AI_DIR}/versions"
MODEL_NAME="Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf"
MODEL_URL="https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB/resolve/main/${MODEL_NAME}"
# X-Linked-ETag publicado por Hugging Face para el commit 0e5d71fc (2026-12-02).
MODEL_SHA256="c8af2b8aea10a690a1d9491db744a9446660173cb38fc489612b556615a69612"
MODEL_PATH="${VERSIONS_DIR}/${MODEL_NAME}"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if [ ! -d "${BASE_DIR}" ]; then
    echo "No se ha encontrado refugiOS en ${BASE_DIR}. Arranca primero refugiOS y completa su instalación base."
    exit 1
fi

sudo apt-get update
sudo apt-get install -y curl aria2 jq dialog
mkdir -p "${VERSIONS_DIR}"

# Instala el motor oficial llamafile sin descargar ningún modelo del catálogo
# estándar de refugiOS. La API de releases publica la suma SHA-256 del asset.
if [ ! -x "${AI_DIR}/llamafile" ]; then
    echo "Descargando el motor llamafile oficial..."
    release=$(curl -fsSL -H 'User-Agent: refugiOS-Nemotron' \
        'https://api.github.com/repos/Mozilla-Ocho/llamafile/releases/latest')
    engine_name=$(printf '%s' "${release}" | jq -r '.assets[] | select(.name | test("^llamafile-[0-9.]+$")) | .name' | head -n1)
    engine_url=$(printf '%s' "${release}" | jq -r '.assets[] | select(.name == '"${engine_name}"') | .browser_download_url')
    engine_sha=$(printf '%s' "${release}" | jq -r '.assets[] | select(.name == '"${engine_name}"') | .digest' | sed 's/^sha256://')
    if [ -z "${engine_name}" ] || [ "${engine_name}" = "null" ] || [ -z "${engine_sha}" ] || [ "${engine_sha}" = "null" ]; then
        echo "No se ha podido localizar una versión verificable de llamafile."
        exit 2
    fi
    curl -fL --continue-at - --output "${VERSIONS_DIR}/${engine_name}" "${engine_url}"
    echo "${engine_sha}  ${VERSIONS_DIR}/${engine_name}" | sha256sum --check --status
    chmod +x "${VERSIONS_DIR}/${engine_name}"
    ln -sfn "versions/${engine_name}" "${AI_DIR}/llamafile"
fi

if [ -f "${MODEL_PATH}" ] && echo "${MODEL_SHA256}  ${MODEL_PATH}" | sha256sum --check --status; then
    echo "Nemotron ya está descargado y verificado."
else
    rm -f "${MODEL_PATH}.partial"
    echo "Descargando Nemotron (5,76 GiB); la descarga se puede reanudar si se interrumpe..."
    aria2c --continue=true --allow-overwrite=true --file-allocation=none \
        --max-connection-per-server=4 --split=4 --min-split-size=16M \
        --dir="${VERSIONS_DIR}" --out="${MODEL_NAME}" "${MODEL_URL}"
    echo "${MODEL_SHA256}  ${MODEL_PATH}" | sha256sum --check --status
fi

ln -sfn "versions/${MODEL_NAME}" "${AI_DIR}/nemotron-model.gguf"

# El usuario ha elegido una instalación de una sola IA. Tras verificar Nemotron,
# libera cualquier modelo estándar que se hubiera instalado temporalmente para
# obtener llamafile. No toca el motor ni otros datos de refugiOS.
for old_model in \
    "Qwen3.5-0.8B-Q4_K_M.gguf" \
    "Qwen3.5-4B-Q4_K_M.gguf" \
    "Qwen3-8B-Q4_K_M.gguf" \
    "Qwen3-14B-Q4_K_M.gguf" \
    "gemma-4-26B-A4B-it-UD-Q4_K_M.gguf"; do
    rm -f "${VERSIONS_DIR}/${old_model}" "${VERSIONS_DIR}/${old_model}.aria2" "${VERSIONS_DIR}/${old_model}.sha256"
done
for old_link in minimal-model.gguf basic-model.gguf intermediate-model.gguf advanced-model.gguf ultra-model.gguf; do
    rm -f "${AI_DIR}/${old_link}"
done

install -m 0755 "${SCRIPT_DIR}/refugios-ai-nemotron.sh" "${BASE_DIR}/Scripts/refugios-ai-nemotron.sh"

mkdir -p "${HOME}/Desktop"
cat > "${HOME}/Desktop/Asistente_Nemotron.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Asistente Nemotron (offline)
Comment=IA local de refugiOS, sin Internet
Exec=${BASE_DIR}/Scripts/refugios-ai-nemotron.sh
Terminal=true
Categories=Utility;
EOF
chmod +x "${HOME}/Desktop/Asistente_Nemotron.desktop"

echo "Nemotron está instalado y verificado. Abre «Asistente Nemotron (offline)» desde el escritorio."
