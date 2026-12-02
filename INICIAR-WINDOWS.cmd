@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0config\selector-windows.ps1" -Root "%~dp0."
exit /b %ERRORLEVEL%
