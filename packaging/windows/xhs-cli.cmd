@echo off
set "DIR=%~dp0"
if not exist "%DIR%.venv\Scripts\python.exe" (
  echo 首次运行，正在建环境...
  call "%DIR%install.bat"
)
"%DIR%.venv\Scripts\python.exe" "%DIR%xhs.py" %*
