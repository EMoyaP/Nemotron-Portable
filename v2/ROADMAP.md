# Plan de evolución y aceptación

Hardware objetivo: Windows Lenovo, 64 GB RAM, 8 GB VRAM. GPU y CPU exactas sin confirmar. SSD: reservar 200 GB; estimación sujeta a tamaños y dependencias definitivos.

1. Mantener legacy/Raspberry Pi y refugiOS operativos. Integrar el MVP, elegir React/TypeScript/Tauri y FastAPI cuando aporte valor; autenticación local, cancelación, streaming y gestión de contexto.
2. Agentes: plan, herramientas con esquemas estrictos, permisos por acción, vista previa de diffs, aprobación para escritura/terminal, límites de tiempo y pasos, registro, sandbox real. MCP local con allowlist, sin acceso general a secretos.
3. Inferencia: perfiles Nanbeige/Clover sujetos a verificar GGUF, licencia y compatibilidad real. Comparar éxito, tiempo hasta primer token, tokens/s, RAM/VRAM, llamadas correctas con igual cuantización/contexto. No inferir equivalencia con Codex a partir de benchmarks ajenos. Cargar un modelo GPU a la vez. Comenzar con 8K contexto.
4. Studio: ComfyUI local, workflow validado FLUX.2 Klein 4B cuantizado. Aceptación: generar y editar imagen local, devolver archivo y liberar GPU antes de reactivar LLM. Wan opcional, solo si viabilidad medida.
5. Visión Qwen-VL, voz Faster-Whisper/Piper y memoria SQLite + índice vectorial local. Consentimiento para guardar memoria; exportar/eliminar datos y evitar embeddings externos.
6. Instalador Windows, dependencias fijadas, catálogo local con hashes/licencias, diagnóstico, sin telemetría, prueba con red desconectada, pruebas de seguridad y recuperación de sesión.

No declarar módulos completados hasta superar sus pruebas. No sustituir la rama principal sin validar la migración.
