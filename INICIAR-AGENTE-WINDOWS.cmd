@echo off
setlocal
set "ROOT=%~dp0"
set "NEMOTRON_NO_BROWSER=1"
call "%ROOT%config\iniciar-nemotron-windows.cmd"
if errorlevel 1 exit /b 1

if not exist "%ROOT%agent\agente_local.py" (
  echo No se encontro el agente local en "%ROOT%agent".
  pause
  exit /b 1
)

mkdir "%ROOT%workspace" 2>NUL
curl.exe --silent --output NUL --max-time 1 http://127.0.0.1:8090/ >NUL 2>&1
if not errorlevel 1 goto :open_browser

where py >NUL 2>&1
if not errorlevel 1 (
  start "Nemotron agente local" /b py -3 "%ROOT%agent\agente_local.py" --workspace "%ROOT%workspace" --port 8090
) else (
  where python >NUL 2>&1
  if errorlevel 1 (
    echo Se necesita Python 3 para el agente. Instala Python 3 y vuelve a ejecutar este lanzador.
    pause
    exit /b 1
  )
  start "Nemotron agente local" /b python "%ROOT%agent\agente_local.py" --workspace "%ROOT%workspace" --port 8090
)

for /L %%I in (1,1,30) do (
  curl.exe --silent --output NUL --max-time 1 http://127.0.0.1:8090/ >NUL 2>&1
  if not errorlevel 1 goto :open_browser
  ping 127.0.0.1 -n 2 >NUL
)
echo El agente no respondio en 30 segundos.
pause
exit /b 1

:open_browser
start "" "http://127.0.0.1:8090"
echo Agente local abierto en el navegador predeterminado.
