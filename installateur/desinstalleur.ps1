# Désinstalle Fiches-Revision (standalone).
#   -Purge : supprime aussi la mémoire (glossaire, paramètres) — sinon conservée.
param([switch]$Purge)

$ErrorActionPreference = "SilentlyContinue"
$app = Join-Path $env:LOCALAPPDATA "Fiches-Revision\app"
if (Test-Path $app) { Remove-Item $app -Recurse -Force; Write-Host "Application supprimée : $app" }

foreach ($lieu in @(
    [Environment]::GetFolderPath("Desktop"),
    (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))) {
    foreach ($nom in @("Fiches-Révision.lnk", "Psychodata.lnk")) {
        $lnk = Join-Path $lieu $nom
        if (Test-Path $lnk) { Remove-Item $lnk -Force; Write-Host "Raccourci supprimé : $lnk" }
    }
}

$docs = [Environment]::GetFolderPath("MyDocuments")
foreach ($nomSkin in @("Fiches-Revision", "Psychodata")) {
    $skin = Join-Path $docs "Rainmeter\Skins\$nomSkin"
    if (Test-Path $skin) { Remove-Item $skin -Recurse -Force; Write-Host "Skin supprimé : $skin" }
}

# anciens restes de l'installation « Psychodata »
$ancienApp = Join-Path $env:LOCALAPPDATA "Psychodata\app"
if (Test-Path $ancienApp) { Remove-Item $ancienApp -Recurse -Force; Write-Host "Ancienne application supprimée : $ancienApp" }

if ($Purge) {
    $mem = Join-Path $env:LOCALAPPDATA "Fiches-Revision"
    Remove-Item $mem -Recurse -Force
    Write-Host "Mémoire (Encyclo) supprimée : $mem"
} else {
    Write-Host "Mémoire conservée dans $env:LOCALAPPDATA\Fiches-Revision (utilisez -Purge pour la supprimer)."
}
Write-Host "Python, ses paquets et Rainmeter ne sont pas désinstallés (mutualisés)."
