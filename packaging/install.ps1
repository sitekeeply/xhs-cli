[CmdletBinding()]
param([string]$Bin=(Join-Path $env:LOCALAPPDATA 'Programs\xhs-cli'),[switch]$NoPath,[switch]$NoShortcut,[string]$ShortcutDirectory=([Environment]::GetFolderPath('DesktopDirectory')))
$ErrorActionPreference='Stop'
$names=@('xhs-cli.exe','xhs-mcp.exe','xhs-cli-gui.exe','xhs-cli.ico')
foreach($name in $names){ if(!(Test-Path -LiteralPath (Join-Path $PSScriptRoot $name) -PathType Leaf)){throw "Extract the entire ZIP: missing $name"} }
New-Item -ItemType Directory -Path $Bin -Force | Out-Null
$Bin=(Resolve-Path -LiteralPath $Bin).Path
if ($Bin -ne $PSScriptRoot){
 foreach($name in $names){ Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $Bin -Force }
 $chrome=Join-Path $PSScriptRoot 'chromium'
 if(Test-Path -LiteralPath $chrome){Copy-Item -LiteralPath $chrome -Destination $Bin -Recurse -Force}
}
if(!$NoPath){
 $current=[Environment]::GetEnvironmentVariable('PATH','User')
 if(($current -split ';') -notcontains $Bin){
  [Environment]::SetEnvironmentVariable('PATH',("$current;$Bin").TrimStart(';'),'User')
 }
 if(($env:PATH -split ';') -notcontains $Bin){$env:PATH="$env:PATH;$Bin"}
}
if(!$NoShortcut){
 $desk=$ShortcutDirectory
 if(-not (Test-Path -LiteralPath $desk -PathType Container)){throw 'Desktop folder is unavailable; use -NoShortcut to skip.'}
 $link=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desk 'xhs-cli.lnk'))
 $link.TargetPath=Join-Path $Bin 'xhs-cli-gui.exe'
 $link.WorkingDirectory=$Bin
 $link.IconLocation=(Join-Path $Bin 'xhs-cli.ico')+',0'
 $link.Save()
}
Write-Output "Installed in $Bin. Reopen Command Prompt or PowerShell, then run xhs-cli --help."
