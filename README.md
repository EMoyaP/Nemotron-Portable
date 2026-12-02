# Nemotron Portable

Paquete portable para ejecutar **NVIDIA Nemotron 3.5 Bolt E4B Q4_K_M** desde una unidad USB en Windows x64 o Raspberry Pi/Linux ARM64.

El repositorio no incluye el modelo GGUF ni binarios descargados. Los actualizadores de la raíz los obtienen desde NVIDIA/Hugging Face y `llama.cpp`, verifican el SHA-256 del modelo y dejan el paquete ejecutable en la misma unidad.

## Preparación

Formatea la unidad USB como exFAT, copia estos archivos a su raíz y ejecuta el actualizador correspondiente con Internet disponible:

- Windows: `ACTUALIZAR-WINDOWS.cmd`
- Raspberry Pi/Linux ARM64: `bash ACTUALIZAR-RASPBERRY.sh`

Los actualizadores descargan el GGUF oficial, el runtime de su plataforma y la documentación de licencia del modelo.

## Inicio

- Windows: doble clic en `INICIAR-WINDOWS.cmd`. Muestra el hardware detectado y permite elegir chatbot Nemotron o agente; ajusta el contexto de Nemotron y solo ofrece Bonsai si hay margen seguro de RAM.
- Raspberry Pi/Linux ARM64: `bash INICIAR-RASPBERRY.sh`. Muestra un selector de chatbot o agente Nemotron y ajusta el contexto según la RAM; requiere una Raspberry Pi 5 con al menos 8 GB de RAM.

En Windows, el selector usa Nemotron a 2.048, 4.096 u 8.192 tokens según RAM total y disponible. El modo agente elige Bonsai solo si el USB contiene su modelo y runtime, hay al menos 16 GB de RAM total y 10 GB disponibles; en caso contrario inicia el agente Nemotron. La GPU se muestra como información: el runtime de Bonsai incluido actualmente es CPU, así que la VRAM no se usa para decidir ni para acelerar Bonsai.

El servidor queda limitado a `http://127.0.0.1:8080`; la API compatible con OpenAI se ofrece en `/v1/chat/completions`.

El modelo se lee desde el USB, pero la inferencia utiliza la CPU, RAM y —si se instala un runtime compatible adicional— GPU del equipo anfitrión. La variante incluida para Windows es CPU universal. Raspberry Pi 5 requiere Linux ARM64 de 64 bits, 16 GB de RAM recomendados y refrigeración activa.

## Agente local con confirmación

Además del chat normal, el paquete incorpora un agente local controlado:

- Windows: doble clic en `INICIAR-AGENTE-WINDOWS.cmd`.
- Raspberry Pi/Linux ARM64: `bash INICIAR-AGENTE-RASPBERRY.sh`.

Se abrirá `http://127.0.0.1:8090`. El agente usa Nemotron mediante la API local. Puede inspeccionar carpetas y archivos de texto de cualquier unidad y consultar el espacio de los discos, siempre en modo de solo lectura y solo tras tu confirmación. Desde la interfaz puedes seleccionar una carpeta existente como `workspace/`: **esa es la única ubicación en la que puede crear o editar archivos**, siempre con confirmación individual. No ejecuta comandos, no requiere servicios cloud ni APIs externas, y no instala software ni eleva privilegios.

La interfaz permite adjuntar archivos, imágenes o capturas pegadas desde el portapapeles. Los conserva dentro de `.uploads/` en la carpeta de trabajo; el agente puede leer los textos. El análisis visual se activa en el agente Bonsai de Windows, que instala el proyector visual oficial junto al modelo.

El agente requiere Python 3, que viene instalado normalmente en Raspberry Pi OS y se comprueba de forma explícita en Windows. El modelo incluido funciona como agente básico; para tareas complejas de programación y razonamiento se puede sustituir por un modelo compatible más potente, siempre que haya RAM y espacio suficientes.

## Agente avanzado Bonsai 2.5 27B (Windows)

Nemotron sigue siendo el modelo portátil de las dos plataformas. En Windows hay un segundo lanzador, `INICIAR-AGENTE-BONSAI-WINDOWS.cmd`, que usa Bonsai 2.5 27B, su proyector visual oficial Q8 y el runtime oficial PrismML; abre su agente en `http://127.0.0.1:8091`. Es completamente local tras la descarga inicial y usa `workspace-bonsai/` como carpeta de trabajo inicial, que se puede cambiar desde la interfaz.

Ejecuta `ACTUALIZAR-WINDOWS.cmd` una vez con Internet para descargar o actualizar Nemotron, Bonsai y ambos runtimes. `ACTUALIZAR-RASPBERRY.sh` actualiza el conjunto compatible de Nemotron y su runtime ARM64; Bonsai se mantiene como opción de Windows hasta disponer de una validación real en Raspberry Pi 5.

## Seguridad y licencias

No se envían prompts a Internet durante la inferencia. Mantén el servidor en localhost salvo que añadas autenticación y controles de herramientas.

Los pesos del modelo se rigen por OpenMDW-1.1 y la base Gemma 4 por Apache-2.0. El actualizador descarga el modelo directamente de NVIDIA y conserva la documentación de licencia en `docs/`.
