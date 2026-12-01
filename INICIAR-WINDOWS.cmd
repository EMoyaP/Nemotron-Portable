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

echo Iniciando Nemotron en http://127.0.0.1:8080
echo Contexto: %NEMOTRON_CONTEXT% tokens. Para detenerlo, pulsa Ctrl+C.
"%ROOT%runtime\windows-x64\llama-server.exe" -m "%MODEL%" --host 127.0.0.1 --port 8080 -c %NEMOTRON_CONTEXT% --jinja
