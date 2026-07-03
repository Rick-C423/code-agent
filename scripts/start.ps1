param(
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8000,
    [switch]$Reload
)

$ErrorActionPreference = "Stop"
$OutputEncoding = [System.Text.UTF8Encoding]::new()
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonPath = Join-Path $ProjectRoot ".venv\python.exe"

if (-not (Test-Path $PythonPath)) {
    throw "Local conda environment was not found. Run .\scripts\setup.ps1 first."
}

Set-Location $ProjectRoot

$BaseUrl = "http://${HostAddress}:$Port"
Write-Host "Starting AI Repository Copilot..."
Write-Host "Web demo: $BaseUrl/"
Write-Host "API docs: $BaseUrl/docs"
Write-Host "Health:   $BaseUrl/health"
Write-Host ""

$Args = @("-m", "uvicorn", "app.main:app", "--host", $HostAddress, "--port", "$Port")
if ($Reload) {
    $Args += "--reload"
}

& $PythonPath @Args
