# xhs-cli Windows installer (PowerShell, run as Administrator for service)
$ErrorActionPreference = "Stop"
$Prefix = "$env:ProgramFiles\xhs-cli"
$Src = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force -Path $Prefix | Out-Null
Copy-Item "$Src\xhs.py","$Src\mcp_server.py","$Src\requirements.txt" $Prefix -Force
if (-not (Test-Path "$Prefix\.venv\Scripts\python.exe")) {
  python -m venv "$Prefix\.venv"
}
& "$Prefix\.venv\Scripts\pip.exe" install -q -r "$Prefix\requirements.txt"
& "$Prefix\.venv\Scripts\playwright.exe" install --only-shell chromium
# command shim on PATH via a .cmd in System32-adjacent user dir
$Bin = "$env:LOCALAPPDATA\Microsoft\WindowsApps"
Set-Content "$Bin\xhs-cli.cmd" "@echo off`r`n`"$Prefix\.venv\Scripts\python.exe`" `"$Prefix\xhs.py`" %*"
Write-Host "Installed. Run: xhs-cli login"
Write-Host "MCP (manual): $Prefix\.venv\Scripts\python.exe $Prefix\mcp_server.py --http 18060"
