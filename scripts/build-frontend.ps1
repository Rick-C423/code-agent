param(
    [switch]$CleanInstall
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Frontend = Join-Path $Root "frontend"

if (-not (Test-Path $Frontend)) {
    throw "frontend directory was not found: $Frontend"
}

Push-Location $Frontend
try {
    if ($CleanInstall -and (Test-Path "node_modules")) {
        Remove-Item -Recurse -Force "node_modules"
    }

    npm install
    npm run type-check
    npm run build
}
finally {
    Pop-Location
}
