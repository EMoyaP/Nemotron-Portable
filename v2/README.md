# Nemotron 2.0 — MVP local

Primera fase de migración, aislada en v2/ para conservar el paquete portable anterior, Raspberry Pi, Bonsai, los agentes existentes y refugiOS. No es aún una sustitución completa de Codex.

## Ejecutar en Windows (Lenovo 64 GB RAM / 8 GB VRAM)

1. Instalar Python 3.10+ y obtener una compilación de llama.cpp compatible con el GGUF elegido y la GPU. El MVP no necesita paquetes de Python adicionales.
2. Descargar un modelo GGUF de una fuente de confianza y verificar licencia y hash. Nanbeige4.3-33B Q4_K_M es el candidato principal; Clover 35B-A3B Q4_K_M, el candidato rápido. Compatibilidad y rendimiento no validados. Ejemplo orientativo:
   ```powershell
   llama-server.exe -m "D:\models\modelo.gguf" --host 127.0.0.1 --port 8080 -c 8192 -ngl 10 --alias local-model
   ```
   Ajustar capas según VRAM libre. No publicar los puertos en la red.
3. Ejecutar INICIAR-NEMOTRON-V2-WINDOWS.cmd desde la raíz y abrir http://127.0.0.1:8765.
4. Copiar archivos de texto a v2/data/projects/ o definir NEMOTRON_PROJECTS antes de iniciar. El MVP no escribe archivos ni ejecuta comandos.

Variables: NEMOTRON_PORT (8765), NEMOTRON_LLM_PORT (8080), NEMOTRON_MODEL (local-model), NEMOTRON_DATA (data), NEMOTRON_PROJECTS (data/projects). Historial en SQLite local, sin cifrado: proteger la carpeta de datos. No versionar pesos, datos, credenciales ni historial.

## Implementado

- Interfaz web local adaptable, historial, modos Chat/Code/Work (roles, no agentes especializados).
- API local compatible con llama.cpp, lista de archivos y lectura opcional dentro del directorio autorizado.
- Validación de origen y tamaño de petición, render de respuestas como texto, sin ejecución automática.
- Pruebas: desde v2/ ejecutar `python -m unittest discover -s tests -v`.

No hay telemetría incorporada al MVP. El servidor solo escucha en loopback y consulta el motor por loopback sin proxy ni redirecciones. No constituye una auditoría de todas las dependencias futuras.

## Pendiente

Validación de los modelos reales en Lenovo, streaming, contexto largo, herramientas y confirmaciones, edición de archivos, Git, sandbox, MCP, memoria semántica, Tauri/React, voz, visión, ComfyUI, vídeo, gestor de VRAM y pruebas de extremo a extremo. El agente legacy conserva sus funciones mientras se integra con permisos revisados. Véase ROADMAP.md.
