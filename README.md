# UGIA Portable

![UGIA Portable](chat/logo.svg)

Asistente de conversación local y portátil, sin agentes, terminal, MCP ni edición autónoma. Windows x64 y Raspberry Pi/Linux ARM64. El repositorio conserva provisionalmente su nombre original en GitHub.

## Uso

- Con Internet, prepara los modelos y runtimes mediante ACTUALIZAR-WINDOWS.cmd o ACTUALIZAR-RASPBERRY.sh. Se conservan los actualizadores y la integración refugiOS existentes.
- Inicia INICIAR-WINDOWS.cmd o INICIAR-RASPBERRY.sh. El selector ofrece chat Nemotron y, en Windows compatible, chat Bonsai.
- Con Python 3.10+ se abre el frontal UGIA con historial SQLite y lectura opcional de archivos de texto de chat/data/projects. Sin Python se abre el chat integrado del runtime (sin marca UGIA).
- Los modelos, conversaciones y archivos permanecen en almacenamiento local. No se incluyen pesos en Git.
- No se ha probado aún el nuevo frontal en Windows/Raspberry Pi ni la compatibilidad visual de Bonsai con este frontal. La versión anterior está en legacy-nemotron.

## Familia UGIA

- Portable: chat transportable, Windows y Raspberry Pi.
- Studio: estación avanzada, desarrollo agéntico y multimodal; rama provisional ugia-studio.
- Móvil: aplicación Android independiente, en diseño; rama provisional ugia-movil.

El nombre del modelo Nemotron se conserva en sus archivos y referencias de licencia. El cambio de marca no cambia la licencia del modelo.

## Preparación y validación

Bonsai es una descarga opcional en Windows: ejecuta `set UGIA_INSTALL_BONSAI=1` antes de ACTUALIZAR-WINDOWS.cmd si lo necesitas. Se conserva el modelo básico Nemotron. Se han añadido manejo de primera instalación, exportación y borrado de conversaciones y selección del identificador real del modelo servido.

Pruebas de API con motor simulado: `python -m unittest discover -s chat/tests -v`. No sustituyen la prueba offline con GGUF en el equipo. Las descargas de modelos y runtimes requieren Internet; los pesos no se versionan.
