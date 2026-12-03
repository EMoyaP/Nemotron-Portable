# UGIA Móvil

![UGIA Móvil](assets/logo.svg)

Proyecto Android independiente de UGIA Portable y UGIA Studio, para conversación privada con modelos de lenguaje en el dispositivo. Esta rama es la base de código provisional hasta crear el repositorio EMoyaP/UGIA-Movil.

## Estado

Prototipo nativo Android: pantalla de inicio con identidad UGIA, selector de GGUF mediante Storage Access Framework y almacenamiento local de la URI del modelo seleccionado. No solicita permiso INTERNET, no usa cuentas, APIs externas ni agentes. **El motor de inferencia todavía no está integrado; no genera respuestas.** No se ha compilado ni probado el APK en un dispositivo.

## Construcción

Abrir este directorio como proyecto en Android Studio con JDK 17 y SDK Android 35. El proyecto fija AGP 8.7.3; sincronizar con Gradle compatible 8.9. La primera sincronización necesita conexión para descargar herramientas. No se incluye Gradle Wrapper ni pesos de modelos.

## Próxima fase

- Integrar llama.cpp mediante NDK/JNI, con modelos GGUF ligeros ARM64 de aproximadamente 1–4B parámetros; elegir según RAM real y pruebas.
- Importación a almacenamiento privado o lectura mediante descriptor compatible, verificación de formato, espacio y licencia; no asumir que cualquier GGUF funciona.
- Generación incremental, cancelación, gestión de contexto, conversación e historial local; manejo de memoria y procesos en segundo plano.
- Probar modo avión, ausencia de tráfico, temperaturas, RAM, latencia y estabilidad en dispositivos reales.
- Distribuir APK firmado tras superar las pruebas. No se incluyen agentes, MCP ni acceso autónomo a archivos.

UGIA es independiente del proveedor de modelos. Las licencias de los pesos y runtimes se gestionarán por separado.
