@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0config\actualizar-windows.ps1"
if errorlevel 1 (
  echo.
  echo La actualizacion no se completo. El paquete anterior se conserva.
) else (
  echo.
  echo Actualizacion completada.
)
pause
