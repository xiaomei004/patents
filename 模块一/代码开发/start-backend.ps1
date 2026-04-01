$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $scriptDir "backend"
$venvDir = Join-Path $backendDir ".venv"
$pythonExe = Join-Path $venvDir "Scripts\\python.exe"
$activateScript = Join-Path $venvDir "Scripts\\Activate.ps1"

Set-Location $backendDir

if (-not (Test-Path $venvDir)) {
    Write-Host "Creating backend virtual environment..."
    python -m venv .venv
}

if (-not (Test-Path $pythonExe)) {
    throw "Backend virtual environment is incomplete: $pythonExe not found."
}

Write-Host "Installing backend dependencies..."
& $pythonExe -m pip install -r requirements.txt

Write-Host "Starting backend at http://localhost:8000 ..."
& $activateScript
uvicorn app.main:app --reload
