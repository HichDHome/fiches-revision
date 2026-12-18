# Désinstalle Psychodata (standalone).
#   -Purge : supprime aussi la mémoire (glossaire, paramètres) — sinon conservée.
param([switch]$Purge)

$ErrorActionPreference = "SilentlyContinue"
$app = Join-Path $env:LOCALAPPDATA "Psychodata\app"
if (Test-Path $app) { Remove-Item $app -Recurse -Force; Write-Host "Application supprimée : $app" }

foreach ($lieu in @(
    [Environment]::GetFolderPath("Desktop"),
    (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))) {
    $lnk = Join-Path $lieu "Psychodata.lnk"
    if (Test-Path $lnk) { Remove-Item $lnk -Force; Write-Host "Raccourci supprimé : $lnk" }
}

$docs = [Environment]::GetFolderPath("MyDocuments")
$skin = Join-Path $docs "Rainmeter\Skins\Psychodata"
if (Test-Path $skin) { Remove-Item $skin -Recurse -Force; Write-Host "Skin supprimé : $skin" }

if ($Purge) {
    $mem = Join-Path $env:LOCALAPPDATA "Psychodata"
    Remove-Item $mem -Recurse -Force
    Write-Host "Mémoire (Encyclo) supprimée : $mem"
} else {
    Write-Host "Mémoire conservée dans $env:LOCALAPPDATA\Psychodata (utilisez -Purge pour la supprimer)."
}
Write-Host "Python, ses paquets et Rainmeter ne sont pas désinstallés (mutualisés)."
