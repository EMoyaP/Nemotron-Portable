#!/usr/bin/env bash
set -euo pipefail

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
total_kib="$(awk '/MemTotal:/ {print $2}' /proc/meminfo)"
available_kib="$(awk '/MemAvailable:/ {print $2}' /proc/meminfo)"
total_gib=$((total_kib / 1024 / 1024))
available_gib=$((available_kib / 1024 / 1024))
cores="$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo '?')"

if (( total_gib < 7 )); then
  echo "Nemotron necesita una Raspberry Pi 5 con al menos 8 GB de RAM; se detectaron aproximadamente ${total_gib} GB." >&2
  exit 1
fi
if (( total_gib >= 12 && available_gib >= 8 )); then CONTEXT_SIZE=4096; else CONTEXT_SIZE=2048; fi
export NEMOTRON_CONTEXT="$CONTEXT_SIZE"

printf '\nNEMOTRON PORTABLE - selector local\n'
printf 'RAM: %s GB total / %s GB disponible | CPU: %s núcleos\n' "$total_gib" "$available_gib" "$cores"
printf 'Perfil Nemotron para Raspberry: %s tokens\n\n' "$CONTEXT_SIZE"
printf '1. Chatbot Nemotron\n2. Agente local Nemotron\n0. Salir\n'
read -r -p 'Elige una opción: ' choice
case "$choice" in
  1) exec bash "$ROOT/config/iniciar-nemotron-raspberry.sh" ;;
  2) exec bash "$ROOT/INICIAR-AGENTE-RASPBERRY.sh" ;;
  *) echo 'No se inicio ningun servicio.' ;;
esac
