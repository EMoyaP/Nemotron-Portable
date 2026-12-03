@echo off
setlocal
for %%I in ("%~dp0..") do set "ROOT=%%~fI\"
set "MODEL=%ROOT%model\Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf"
set "RUNTIME=%ROOT%runtime\windows-x64\llama-server.exe"
if "%NEMOTRON_CONTEXT%"=="" set "NEMOTRON_CONTEXT=4096"

if not exist "%MODEL%" (
  echo No se encontro el modelo en "%MODEL%".
  echo Conecta el USB completo y vuelve a intentarlo.
  exit /b 1
)
if not exist "%RUNTIME%" (
  echo No se encontro el runtime de Windows en "%RUNTIME%".
  echo Ejecuta ACTUALIZAR-WINDOWS.cmd con Internet y vuelve a intentarlo.
  exit /b 1
)

curl.exe --silent --fail --output NUL --max-time 1 http://127.0.0.1:8080/health >NUL 2>&1
if not errorlevel 1 goto :open_browser

echo Iniciando Nemotron en http://127.0.0.1:8080
echo Contexto seleccionado: %NEMOTRON_CONTEXT% tokens.
start "Nemotron local" /b "%RUNTIME%" -m "%MODEL%" --host 127.0.0.1 --port 8080 -c %NEMOTRON_CONTEXT% --jinja

for /L %%I in (1,1,60) do (
  curl.exe --silent --fail --output NUL --max-time 1 http://127.0.0.1:8080/health >NUL 2>&1
  if not errorlevel 1 goto :open_browser
  ping 127.0.0.1 -n 2 >NUL
)

echo El servidor no respondio en 60 segundos. Revisa la ventana "Nemotron local".
exit /b 1

:open_browser
if "%NEMOTRON_NO_BROWSER%"=="1" (
  echo Servidor local disponible en http://127.0.0.1:8080
  exit /b 0
)
where python >NUL 2>&1
if errorlevel 1 (
  start "" "http://127.0.0.1:8080"
  exit /b 0
)
set "UGIA_LLM_PORT=8080"
set "UGIA_MODEL=Nemotron"
python "%ROOT%chat\app.py"
