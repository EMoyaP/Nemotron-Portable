@echo off
setlocal
if not exist "%~dp0studio-config.json" (echo Ejecuta INSTALAR-UGIA-STUDIO.cmd primero. & pause & exit /b 1)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\launch.ps1"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" pause
exit /b %RC%
