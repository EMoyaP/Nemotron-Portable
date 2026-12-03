# UGIA Studio

Local agentic and multimodal AI workstation for Windows. This repository tree is a standalone MVP extracted from Nemotron Portable. The legacy portable application is not included.

## Quick start

1. Install Python 3.10+ and a compatible llama.cpp runtime. Obtain a trusted GGUF model and verify its license and checksum.
2. Start the model server on loopback. Example (adjust offload and context to available VRAM):
   ```powershell
   llama-server.exe -m "D:\models\modelo.gguf" --host 127.0.0.1 --port 8080 -c 8192 -ngl 10 --alias local-model
   ```
3. Double-click `INICIAR-UGIA-STUDIO-WINDOWS.cmd` and open http://127.0.0.1:8765.
4. Put text files into `data/projects/` or set `NEMOTRON_PROJECTS` before launch.

Target: Lenovo Windows, 64 GB RAM / 8 GB VRAM. Reserve up to 200 GB SSD for future full installation. Nanbeige4.3-33B and Clover 35B-A3B are candidates pending local verification, not bundled.

## Current MVP

- Local web chat, SQLite conversation history, Chat/Code/Work prompt modes and optional project text reading.
- Loopback-only backend, no external inference APIs or runtime telemetry in this code.
- No autonomous tools, file writes or terminal execution. No image, voice, video or VRAM management yet.
- Existing NEMOTRON_* environment variables retained for compatibility: NEMOTRON_PORT, NEMOTRON_LLM_PORT, NEMOTRON_MODEL, NEMOTRON_DATA, NEMOTRON_PROJECTS.
- Run tests: `python -m unittest discover -s tests -v`.

See [ROADMAP.md](ROADMAP.md) for acceptance criteria. No model weights, user history or downloaded runtimes are committed. The MVP has not been validated on the target hardware.

## Herramientas del frontal

- Archivos e imágenes, arrastrar y soltar, Ctrl+V, portapapeles, captura de ventana/pantalla y cámara mediante permisos del navegador. Se pueden quitar adjuntos antes de enviar.
- Seis adjuntos, máximo 12 MiB cada uno; texto UTF-8 y extracción básica de DOCX/PPTX/XLSX. PDF textual requiere pypdf; OCR no integrado. No conserva tablas ni maquetación.
- Las imágenes necesitan un modelo visual local con su proyector, configurado mediante UGIA_VISION_PORT y UGIA_VISION_MODEL. Si falta, se rechaza la petición; nunca se usa una API externa.
- El historial guarda el nombre de los adjuntos, no los binarios. La exportación y eliminación operan sobre conversaciones locales. Las pruebas nuevas están en tests/test_attachments.py. No se ha validado aún con modelos reales.
