@echo off
setlocal
set "ROOT=%~dp0"
set "MODEL=%ROOT%bonsai\model\Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf"
set "MMPROJ=%ROOT%bonsai\model\Ternary-Bonsai-2.5-27B-mmproj-Q8_0.gguf"
set "RUNTIME=%ROOT%bonsai\runtime\windows-x64\llama-server.exe"
if "%BONSAI_CONTEXT%"=="" set "BONSAI_CONTEXT=8192"

if not exist "%MODEL%" (
  echo No se encontro el modelo Bonsai en "%MODEL%".
  echo Ejecuta ACTUALIZAR-WINDOWS.cmd con Internet para instalarlo en el USB.
  pause
  exit /b 1
)
if not exist "%RUNTIME%" (
  echo No se encontro el runtime oficial de Bonsai.
  echo Ejecuta ACTUALIZAR-WINDOWS.cmd con Internet para instalarlo en el USB.
  pause
  exit /b 1
)
if not exist "%MMPROJ%" (
  echo No se encontro el proyector visual de Bonsai.
  echo Ejecuta ACTUALIZAR-WINDOWS.cmd con Internet para instalarlo en el USB.
  pause
  exit /b 1
)
curl.exe --silent --fail --output NUL --max-time 1 http://127.0.0.1:8081/health >NUL 2>&1
if not errorlevel 1 goto :open_chat

echo Iniciando Bonsai 2.5 27B en http://127.0.0.1:8081
echo Contexto: %BONSAI_CONTEXT% tokens.
start "Bonsai local" /b "%RUNTIME%" -m "%MODEL%" --mmproj "%MMPROJ%" --host 127.0.0.1 --port 8081 -c %BONSAI_CONTEXT% --jinja
for /L %%I in (1,1,90) do (
  curl.exe --silent --fail --output NUL --max-time 1 http://127.0.0.1:8081/health >NUL 2>&1
  if not errorlevel 1 goto :open_chat
  ping 127.0.0.1 -n 2 >NUL
)
echo El servidor Bonsai no respondio en 90 segundos. Revisa la ventana "Bonsai local".
pause
exit /b 1

:open_chat
where python >NUL 2>&1
if errorlevel 1 (
  start "" "http://127.0.0.1:8081"
  exit /b 0
)
set "UGIA_LLM_PORT=8081"
set "UGIA_MODEL=Bonsai"
python "%ROOT%chat\app.py"
