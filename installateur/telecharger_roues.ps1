# Télécharge les roues (wheels) des dépendances pour installer hors ligne.
# Une par version courante de Python Windows 64 bits.

$ErrorActionPreference = "Stop"
$wheels = Join-Path $PSScriptRoot "wheels"
New-Item -ItemType Directory -Force -Path $wheels | Out-Null
foreach ($v in @("3.10", "3.11", "3.12", "3.13")) {
    Write-Host "Téléchargement des roues pour Python $v..."
    pip download -r (Join-Path (Split-Path -Parent $PSScriptRoot) "requirements.txt") `
        -d $wheels --only-binary=:all: `
        --python-version $v --platform win_amd64 --implementation cp
}
Write-Host "Roues prêtes dans $wheels"
