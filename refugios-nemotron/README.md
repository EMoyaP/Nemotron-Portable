# Nemotron para refugiOS

Esta integración instala **NVIDIA Nemotron 3.5 Bolt E4B Q4_K_M** como la única
IA local de refugiOS. Es para la imagen x86-64 de PC; una Raspberry Pi necesita
su instalación ARM independiente de refugiOS.

El modelo ocupa 6.18 GB, se verifica con SHA-256 y se arranca con un contexto de
2048 tokens para preservar memoria. Requiere 8 GB de RAM como mínimo y 12 GB o
más para un uso razonable. No descarga ni usa modelos Qwen/Gemma de refugiOS.

El primer arranque y la instalación requieren red. Una vez descargado, el
lanzador funciona en `http://127.0.0.1:8080` sin Internet ni API.
