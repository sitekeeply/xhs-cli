# Register xhs-mcp as a Windows service (auto-start), run by MSI after env setup
$Prefix = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = "$Prefix\.venv\Scripts\python.exe"
if (Get-Service xhs-mcp -ErrorAction SilentlyContinue) {
  Stop-Service xhs-mcp -Force -ErrorAction SilentlyContinue
  sc.exe delete xhs-mcp | Out-Null
  Start-Sleep 2
}
sc.exe create xhs-mcp binPath= "`"$Python`" `"$Prefix\mcp_server.py`" --http 18060" start= auto DisplayName= "xhs-cli MCP Server" | Out-Null
sc.exe description xhs-mcp "Read-only Xiaohongshu search/view MCP server (HTTP 18060)" | Out-Null
sc.exe failure xhs-mcp reset= 86400 actions= restart/3000/restart/3000/restart/3000 | Out-Null
Start-Service xhs-mcp -ErrorAction SilentlyContinue

# Desktop + Start Menu shortcuts to the GUI
$Wsh = New-Object -ComObject WScript.Shell
foreach ($Dir in @("$env:PUBLIC\Desktop", "$env:ProgramData\Microsoft\Windows\Start Menu\Programs")) {
  $Link = $Wsh.CreateShortcut("$Dir\xhs-cli.lnk")
  $Link.TargetPath = "$Prefix\xhs-cli-gui.cmd"
  $Link.WorkingDirectory = $Prefix
  $Link.Description = "xhs-cli 窗口程序"
  $Link.Save()
}
