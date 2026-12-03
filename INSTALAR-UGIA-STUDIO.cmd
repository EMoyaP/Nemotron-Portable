@echo off
setlocal
set /p "CLOVER=Instalar Clover adicional (S/N)? "
set "OPT=-SkipClover"
if /i "%CLOVER%"=="S" set "OPT="
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\bootstrap.ps1" %OPT%
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo Instalacion incompleta. Consulta data\setup.log.
pause
exit /b %RC%
