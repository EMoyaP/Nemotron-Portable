#!/usr/bin/env bash
set -euo pipefail

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
MODEL="$ROOT/model/Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf"
MODEL_TMP="$MODEL.download"
STAGE="$ROOT/_update-raspberry"
API_HEADERS=(-H 'User-Agent: Nemotron-Portable-Updater')

cleanup() { rm -rf -- "$STAGE" "$MODEL_TMP"; }
trap cleanup EXIT
mkdir -p -- "$STAGE" "$ROOT/model" "$ROOT/runtime"

echo "Consultando la version oficial del modelo..."
expected_hash="$(curl -fsSL "${API_HEADERS[@]}" 'https://huggingface.co/api/models/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB/tree/main?recursive=false&expand=true' | python3 -c 'import json,sys; print(next(x["lfs"]["oid"] for x in json.load(sys.stdin) if x.get("path") == "Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf"))')"
current_hash=""
if [[ -f "$MODEL" ]]; then current_hash="$(sha256sum "$MODEL" | awk '{print $1}')"; fi

if [[ "$current_hash" != "$expected_hash" ]]; then
  echo "Descargando el modelo oficial actualizado..."
  curl -fL --retry 3 -C - -o "$MODEL_TMP" 'https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB/resolve/main/Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf?download=true'
  downloaded_hash="$(sha256sum "$MODEL_TMP" | awk '{print $1}')"
  [[ "$downloaded_hash" == "$expected_hash" ]] || { echo "Error: el hash del modelo no coincide." >&2; exit 1; }
  if [[ -f "$MODEL" ]]; then mv "$MODEL" "$MODEL.previous"; fi
  mv "$MODEL_TMP" "$MODEL"
  rm -f -- "$MODEL.previous"
else
  echo "El modelo ya esta actualizado."
fi

mkdir -p "$ROOT/docs"
curl -fsSL -o "$ROOT/docs/LICENSE.OpenMDW-1.1.txt" 'https://github.com/OpenMDW/OpenMDW/raw/main/1.1/LICENSE.OpenMDW-1.1'
curl -fsSL -o "$ROOT/docs/NVIDIA-MODEL-CARD.md" 'https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB/raw/main/README.md'

echo "Consultando la version ARM64 de llama.cpp..."
tag="$(curl -fsSL "${API_HEADERS[@]}" 'https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=1' | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["tag_name"])')"
current_version="$(cat "$ROOT/runtime/raspberry-pi-arm64/VERSION.txt" 2>/dev/null || true)"
if [[ "$current_version" != "$tag" ]]; then
  archive="$STAGE/llama-arm64.tar.gz"
  curl -fL --retry 3 -o "$archive" "https://github.com/ggml-org/llama.cpp/releases/download/$tag/llama-$tag-bin-ubuntu-arm64.tar.gz"
  mkdir -p "$STAGE/runtime"
  tar -xzf "$archive" -C "$STAGE/runtime"
  [[ -f "$STAGE/runtime/llama-$tag/llama-server" ]] || { echo "Error: runtime ARM64 incompleto." >&2; exit 1; }
  printf '%s\n' "$tag" > "$STAGE/runtime/VERSION.txt"
  if [[ -d "$ROOT/runtime/raspberry-pi-arm64" ]]; then mv "$ROOT/runtime/raspberry-pi-arm64" "$ROOT/runtime/raspberry-pi-arm64.previous"; fi
  mv "$STAGE/runtime" "$ROOT/runtime/raspberry-pi-arm64"
  rm -rf -- "$ROOT/runtime/raspberry-pi-arm64.previous"
  echo "Runtime ARM64 actualizado a $tag."
else
  echo "El runtime ARM64 ya esta actualizado."
fi
