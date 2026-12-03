@echo off
setlocal
cd /d "%~dp0v2"
where python >nul 2>nul || (echo Instala Python 3.10 o superior. & pause & exit /b 1)
echo Nemotron 2.0 - http://127.0.0.1:8765
echo Requiere un servidor llama.cpp local ya iniciado en el puerto 8080.
python app.py
pause
