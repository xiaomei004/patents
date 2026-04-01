$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendScript = Join-Path $scriptDir "start-backend.ps1"
$frontendScript = Join-Path $scriptDir "start-frontend.ps1"

if (-not (Test-Path $backendScript)) {
    throw "Backend startup script not found: $backendScript"
}

if (-not (Test-Path $frontendScript)) {
    throw "Frontend startup script not found: $frontendScript"
}

Write-Host "Opening backend and frontend in separate PowerShell windows..."

Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$backendScript`""
)

Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$frontendScript`""
)
