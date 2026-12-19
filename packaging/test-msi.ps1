param([Parameter(Mandatory=$true)][string]$Name)
$mcpTestPython=(Get-Command python -CommandType Application | Select-Object -First 1).Source
$ErrorActionPreference='Stop'
$packages=@(Get-ChildItem -LiteralPath dist -File -Filter "$Name-*-x64.msi")
if($packages.Count -ne 1){throw "Expected exactly one MSI"}
$package=$packages[0].FullName
$exe=Join-Path $env:ProgramFiles "$Name/$Name.exe"
$gui=Join-Path $env:ProgramFiles "$Name/$Name-gui.exe"
if(Test-Path -LiteralPath $exe){throw "Installer acceptance expects a clean Windows runner"}
function Invoke-Msi([string]$Verb) {
 $log=Join-Path $env:RUNNER_TEMP ("$Name-msi-"+$Verb.Substring(1)+".log")
 $p=Start-Process -FilePath msiexec.exe -ArgumentList @($Verb, ('"'+$package+'"'), '/qn', '/norestart', '/L*v', ('"'+$log+'"')) -PassThru -WindowStyle Hidden
 if(!$p.WaitForExit(90000)){
  Stop-Process -Id $p.Id -Force
  if(Test-Path -LiteralPath $log){Get-Content -LiteralPath $log -Tail 40}
  throw "MSI $Verb timed out"
 }
 if($p.ExitCode -notin 0,3010){
  if(Test-Path -LiteralPath $log){Get-Content -LiteralPath $log -Tail 40}
  throw "MSI $Verb failed with exit $($p.ExitCode)"
 }
}
try {
 Invoke-Msi '/i'
 if(!(Test-Path -LiteralPath $exe) -or !(Test-Path -LiteralPath $gui)){throw 'PE files not installed'}
 $machine=[Environment]::GetEnvironmentVariable('PATH','Machine')
 $bin=Split-Path -Parent $exe
 if((($machine -split ';') | ForEach-Object {$_.TrimEnd([char]92)}) -notcontains $bin.TrimEnd([char]92)){throw 'MSI did not register PATH'}
 $env:PATH="$bin;$env:SystemRoot\System32;$env:SystemRoot"
 $env:MAIL_CLI_CONFIG_DIR=Join-Path $env:RUNNER_TEMP 'mail-msi-smoke'
 $env:XHS_PROFILE=Join-Path $env:RUNNER_TEMP 'xhs-msi-smoke'
 foreach($opt in '--version','--help'){
  cmd.exe /d /c "$Name $opt"
  if($LASTEXITCODE -ne 0){throw "CMD could not run $Name $opt"}
  & (Join-Path $env:SystemRoot "System32/WindowsPowerShell/v1.0/powershell.exe") -NoProfile -NonInteractive -Command "$Name $opt"
  if($LASTEXITCODE -ne 0){throw "PowerShell could not run $Name $opt"}
 }
 $candidates=@(
  (Join-Path ([Environment]::GetFolderPath('CommonDesktopDirectory')) "$Name.lnk"),
  (Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) "$Name.lnk")
 )
 $link=$candidates | Where-Object {Test-Path -LiteralPath $_ -PathType Leaf} | Select-Object -First 1
 if(!$link){throw 'MSI desktop shortcut missing'}
 $installer=New-Object -ComObject WindowsInstaller.Installer
 $database=$installer.OpenDatabase($package,0)
 $view=$database.OpenView('SELECT `Icon_`, `IconIndex` FROM `Shortcut`')
 $view.Execute()
 $row=$view.Fetch()
 if(!$row -or $row.StringData(1) -ne 'XhsShortcutIcon.exe' -or $row.IntegerData(2) -ne 0){throw 'MSI shortcut icon was not explicitly packaged'}
 $shellLink=(New-Object -ComObject WScript.Shell).CreateShortcut($link)
 $iconPath=[Environment]::ExpandEnvironmentVariables(($shellLink.IconLocation -replace ',\s*-?\d+$','').Trim([char]34))
 if(!$iconPath -or !(Test-Path -LiteralPath $iconPath -PathType Leaf)){throw 'Desktop shortcut does not resolve the real icon file'}
 Start-Process -FilePath $link -WindowStyle Hidden
 $seen=$false
 for($i=0;$i -lt 40;$i++){
  $app=Get-Process -Name "$Name-gui" -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $gui -and $_.MainWindowTitle -eq $Name}
  if($app){$seen=$true;break}
  Start-Sleep -Milliseconds 500
 }
 if(!$seen){throw 'MSI shortcut did not open its GUI'}
 $env:MCP_TEST_BINARY=Join-Path (Split-Path $exe -Parent) 'xhs-mcp.exe'
 try {
   & $mcpTestPython -m unittest discover -s tests -p test_local_mcp.py -v
   if ($LASTEXITCODE -ne 0) { throw 'Installed MCP service regression test failed' }
 } finally { Remove-Item Env:MCP_TEST_BINARY -ErrorAction SilentlyContinue }
 Write-Output "Verified $Name MSI: installed executables, machine PATH, both shells and desktop shortcut."
} finally {
 Get-Process -Name "$Name-gui" -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $gui} | Stop-Process -Force
 Invoke-Msi '/x'
}
