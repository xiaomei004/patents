$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$frontendDir = Join-Path $scriptDir "frontend"
$nodeModulesDir = Join-Path $frontendDir "node_modules"
$packageJson = Join-Path $frontendDir "package.json"
$lockFile = Join-Path $frontendDir "package-lock.json"
$stampFile = Join-Path $frontendDir ".node-modules-installed"

Set-Location $frontendDir

if (
    -not (Test-Path $nodeModulesDir) -or
    -not (Test-Path $stampFile) -or
    ((Test-Path $packageJson) -and ((Get-Item $packageJson).LastWriteTimeUtc -gt (Get-Item $stampFile).LastWriteTimeUtc)) -or
    ((Test-Path $lockFile) -and ((Get-Item $lockFile).LastWriteTimeUtc -gt (Get-Item $stampFile).LastWriteTimeUtc))
) {
    Write-Host "Installing frontend dependencies..."
    npm install
    Set-Content -Path $stampFile -Value (Get-Date).ToString("o")
} else {
    Write-Host "Frontend dependencies already installed. Skipping npm install."
}

Write-Host "Starting frontend at http://localhost:3000 ..."
npm run dev
