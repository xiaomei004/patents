$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $scriptDir "backend"
$venvDir = Join-Path $backendDir ".venv"
$pythonExe = Join-Path $venvDir "Scripts\\python.exe"
$requirementsFile = Join-Path $backendDir "requirements.txt"
$stampFile = Join-Path $venvDir ".requirements-installed"

Set-Location $backendDir

if (-not (Test-Path $venvDir)) {
    Write-Host "Creating backend virtual environment..."
    python -m venv .venv
}

if (-not (Test-Path $pythonExe)) {
    throw "Backend virtual environment is incomplete: $pythonExe not found."
}

if (-not (Test-Path $stampFile) -or ((Get-Item $requirementsFile).LastWriteTimeUtc -gt (Get-Item $stampFile).LastWriteTimeUtc)) {
    Write-Host "Installing backend dependencies..."
    & $pythonExe -m pip install -r requirements.txt
    Set-Content -Path $stampFile -Value (Get-Date).ToString("o")
} else {
    Write-Host "Backend dependencies already installed. Skipping pip install."
}

Write-Host "Starting backend at http://localhost:8000 ..."
& $pythonExe -m uvicorn app.main:app --reload
