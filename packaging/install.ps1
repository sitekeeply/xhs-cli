# xhs-cli Windows installer (PowerShell, run as Administrator for service)
$ErrorActionPreference = "Stop"
$Src = Split-Path -Parent $MyInvocation.MyCommand.Path
# MSI 装到 Program Files (x86)，以脚本所在目录为准，避免路径对不上
$Prefix = if (Test-Path "$Src\xhs.py") { $Src } else { "$env:ProgramFiles\xhs-cli" }
Start-Transcript -Path "$Prefix\install.log" -Append | Out-Null
New-Item -ItemType Directory -Force -Path $Prefix | Out-Null
Copy-Item "$Src\xhs.py","$Src\mcp_server.py","$Src\xhs_gui.py","$Src\requirements.txt" $Prefix -Force
if (-not (Test-Path "$Prefix\.venv\Scripts\python.exe")) {
  python -m venv "$Prefix\.venv"
}
& "$Prefix\.venv\Scripts\pip.exe" install -q -r "$Prefix\requirements.txt"
& "$Prefix\.venv\Scripts\playwright.exe" install --only-shell chromium
# command shim + machine PATH (so any terminal finds xhs-cli)
Set-Content "$Prefix\xhs-cli.cmd" "@echo off`r`n`"$Prefix\.venv\Scripts\python.exe`" `"$Prefix\xhs.py`" %*"
Set-Content "$Prefix\xhs-cli-gui.cmd" "@echo off`r`nstart `"`" `"$Prefix\.venv\Scripts\pythonw.exe`" `"$Prefix\xhs_gui.py`""
$MachinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
if ($MachinePath -notlike "*$Prefix*") {
  [Environment]::SetEnvironmentVariable("Path", "$MachinePath;$Prefix", "Machine")
}
Write-Host "Installed. Open a NEW terminal, run: xhs-cli login  (GUI: xhs-cli-gui)"
Write-Host "MCP (manual): $Prefix\.venv\Scripts\python.exe $Prefix\mcp_server.py --http 18060"
