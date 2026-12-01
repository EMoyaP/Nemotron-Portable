@echo off
setlocal
set "ROOT=%~dp0"
set "MODEL=%ROOT%model\Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf"
if "%NEMOTRON_CONTEXT%"=="" set "NEMOTRON_CONTEXT=4096"

if not exist "%MODEL%" (
  echo No se encontro el modelo en "%MODEL%".
  echo Conecta el USB completo y vuelve a intentarlo.
  pause
  exit /b 1
)

curl.exe --silent --output NUL --max-time 1 http://127.0.0.1:8080/ >NUL 2>&1
if not errorlevel 1 goto :open_browser

echo Iniciando Nemotron en http://127.0.0.1:8080
echo Contexto: %NEMOTRON_CONTEXT% tokens.
start "Nemotron local" /b "%ROOT%runtime\windows-x64\llama-server.exe" -m "%MODEL%" --host 127.0.0.1 --port 8080 -c %NEMOTRON_CONTEXT% --jinja

for /L %%I in (1,1,60) do (
  curl.exe --silent --output NUL --max-time 1 http://127.0.0.1:8080/ >NUL 2>&1
  if not errorlevel 1 goto :open_browser
  ping 127.0.0.1 -n 2 >NUL
)

echo El servidor no respondio en 60 segundos. Revisa la ventana "Nemotron local".
pause
exit /b 1

:open_browser
if "%NEMOTRON_NO_BROWSER%"=="1" (
  echo Servidor local disponible en http://127.0.0.1:8080
  exit /b 0
)
start "" "http://127.0.0.1:8080"
echo Interfaz abierta en el navegador predeterminado.
