@echo off
set "DIR=%~dp0"
if not exist "%DIR%.venv\Scripts\pythonw.exe" (
  echo 首次运行，正在建环境，请稍等...
  call "%DIR%install.bat"
)
start "" "%DIR%.venv\Scripts\pythonw.exe" "%DIR%xhs_gui.py"
