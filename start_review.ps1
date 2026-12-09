# Windows (PowerShell) wrapper for start_review.sh:  .\start_review.ps1   (writes OFF)
#                                                   .\start_review.ps1 --enable-writes   (writes ON)
# It runs the same bash script through Git Bash, so Linux and Windows behave identically.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$candidates = @(
  "$env:ProgramFiles\Git\bin\bash.exe",
  "${env:ProgramFiles(x86)}\Git\bin\bash.exe",
  "$env:LOCALAPPDATA\Programs\Git\bin\bash.exe"
)
$bash = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $bash) {
  $cmd = Get-Command bash.exe -ErrorAction SilentlyContinue
  if ($cmd -and $cmd.Source -notlike "*\System32\*") { $bash = $cmd.Source }
}
if (-not $bash) {
  Write-Host "Git Bash was not found. Install Git for Windows (https://git-scm.com/download/win), or use WSL: wsl ./start_review.sh"
  exit 1
}
& $bash (Join-Path $here "start_review.sh") @args
exit $LASTEXITCODE
