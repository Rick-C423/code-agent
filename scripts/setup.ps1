$ErrorActionPreference = "Stop"
$OutputEncoding = [System.Text.UTF8Encoding]::new()
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$EnvPath = Join-Path $ProjectRoot ".venv"
$PythonPath = Join-Path $EnvPath "python.exe"
$RequirementsPath = Join-Path $ProjectRoot "requirements.txt"
$EnvExamplePath = Join-Path $ProjectRoot ".env.example"
$EnvFilePath = Join-Path $ProjectRoot ".env"

Set-Location $ProjectRoot

if (-not (Get-Command conda -ErrorAction SilentlyContinue)) {
    throw "conda was not found. Install Miniconda or add conda to PATH, then rerun this script."
}

if (-not (Test-Path $PythonPath)) {
    Write-Host "Creating local conda environment at .venv with Python 3.12..."
    conda create -p $EnvPath python=3.12 -y
} else {
    Write-Host "Reusing existing local conda environment at .venv."
}

Write-Host "Installing Python dependencies..."
& $PythonPath -m pip install -r $RequirementsPath

if (-not (Test-Path $EnvFilePath)) {
    Copy-Item -LiteralPath $EnvExamplePath -Destination $EnvFilePath
    Write-Host "Created .env from .env.example. Add API keys there when you need LLM or RAG generation."
} else {
    Write-Host ".env already exists; leaving it unchanged."
}

Write-Host ""
Write-Host "Setup complete."
Write-Host "Start the API with: .\scripts\start.ps1"
