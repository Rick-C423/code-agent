$ErrorActionPreference = "Stop"
$OutputEncoding = [System.Text.UTF8Encoding]::new()
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonPath = Join-Path $ProjectRoot ".venv\python.exe"

if (-not (Test-Path $PythonPath)) {
    throw "Local conda environment was not found. Run .\scripts\setup.ps1 first."
}

Set-Location $ProjectRoot
& $PythonPath -m pytest -q
