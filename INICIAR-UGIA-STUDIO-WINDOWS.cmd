@echo off
setlocal
if not exist "%~dp0studio-config.json" (echo Ejecuta INSTALAR-UGIA-STUDIO.cmd primero. & pause & exit /b 1)
set /p "CHOICE=Modelo: 1 Nanbeige / 2 Clover (si instalado): "
set "MODEL=nanbeige"
if "%CHOICE%"=="2" set "MODEL=clover"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\launch.ps1" -Model %MODEL%
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" pause
exit /b %RC%
