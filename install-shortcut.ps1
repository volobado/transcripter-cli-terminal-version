# Creates a "Transcripter" shortcut on the Desktop.
# Drag audio or video files onto it: the transcript appears next to each file and opens in Notepad.
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$bat = Join-Path $here 'transcripter-drop.bat'
$lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Transcripter.lnk'

$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = $bat
$s.WorkingDirectory = $here
$s.Description = 'Drop audio or video files here to transcribe them'
$buzz = Join-Path ${env:ProgramFiles(x86)} 'Buzz\Buzz.exe'
if (Test-Path $buzz) { $s.IconLocation = "$buzz,0" } else { $s.IconLocation = "$env:SystemRoot\System32\shell32.dll,168" }
$s.Save()
Write-Host "Shortcut created: $lnk"
