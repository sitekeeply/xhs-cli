@echo off
powershell.exe -ExecutionPolicy Bypass -File "%~dp0install.ps1"
powershell.exe -ExecutionPolicy Bypass -File "%~dp0setup-service.ps1"
exit /b 0
