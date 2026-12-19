@echo off
setlocal
set "DIR=%~dp0"
cd /d "%DIR%"

set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py"
if defined PY goto found
where python >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto found
for /d %%D in ("C:\Program Files\Python3*") do set "PY=%%D\python.exe"
if defined PY goto found
for /d %%D in ("C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python3*") do set "PY=%%D\python.exe"
if defined PY goto found
echo [xhs-cli] Python not found. Install Python 3.10+ with Add to PATH.
pause
exit /b 1

:found
echo [xhs-cli] Python: %PY%
if exist "%DIR%.venv\Scripts\python.exe" goto deps
%PY% -m venv "%DIR%.venv"

:deps
"%DIR%.venv\Scripts\pip.exe" install -q -r "%DIR%requirements.txt"
"%DIR%.venv\Scripts\playwright.exe" install --only-shell chromium
"%DIR%.venv\Scripts\python.exe" "%DIR%setup_env.py" "%DIR%"

echo [xhs-cli] Done. Open a NEW terminal: xhs-cli login
endlocal
