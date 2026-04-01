$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$frontendDir = Join-Path $scriptDir "frontend"
$nodeModulesDir = Join-Path $frontendDir "node_modules"

Set-Location $frontendDir

if (-not (Test-Path $nodeModulesDir)) {
    Write-Host "Installing frontend dependencies..."
    npm install
}

Write-Host "Starting frontend at http://localhost:3000 ..."
npm run dev
