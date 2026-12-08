# voicemate installer for Windows. Run from the voicemate folder in PowerShell:
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
$ErrorActionPreference = "Stop"
$Src = $PSScriptRoot
$App = Join-Path $env:USERPROFILE ".voicemate\app"

$Py = $null
foreach ($v in "3.13","3.12","3.11","3.10") {
  try { & py "-$v" -c "import sys" 2>$null; if ($LASTEXITCODE -eq 0) { $Py = @("py","-$v"); break } } catch {}
}
if (-not $Py) { Write-Host "Need Python 3.10-3.13 from https://www.python.org/downloads/ (tick 'Add to PATH'), then re-run."; exit 1 }

Write-Host "Installing voicemate ..."
& $Py[0] $Py[1] -m venv $App
& "$App\Scripts\python.exe" -m pip install -q --upgrade pip
& "$App\Scripts\pip.exe" install -q $Src

$Scripts = "$App\Scripts"
$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (($UserPath -split ";") -notcontains $Scripts) {
  [Environment]::SetEnvironmentVariable("Path", "$UserPath;$Scripts", "User")
  Write-Host "Added $Scripts to your PATH (open a new terminal to use the commands)."
}
& "$Scripts\voicemate.exe" setup @args
