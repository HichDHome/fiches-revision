# Crée un paquet ZIP autonome à partager (ex. avec ton frère) :
#   powershell -ExecutionPolicy Bypass -File installateur\creer_paquet.ps1
# Le ZIP contient l'application + le skin + l'installeur (hors ligne si
# installateur\wheels existe). Le destinataire dézippe puis double-clique
# sur Installer-Fiches-Revision.bat.

$ErrorActionPreference = "Stop"
$racine = Split-Path -Parent $PSScriptRoot
$dest = Join-Path $racine "distribution"
if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
New-Item -ItemType Directory -Force -Path "$dest\Fiches-Revision" | Out-Null
$c = "$dest\Fiches-Revision"

foreach ($f in @(
    "interface.py", "fiche_gui.py", "memoire.py", "parametres.py", "analyser_cours.py",
    "lire_documents.py", "generateur_docx.py", "apprendre_wiki.py",
    "extraire_texte.py", "glossaire_gui.py", "icones.py", "generer_icones.py",
    "recherche.py",
    "sources.json", "requirements.txt", "LISEZMOI.md", "generer_icones.py")) {
    if (Test-Path (Join-Path $racine $f)) {
        Copy-Item (Join-Path $racine $f) $c -Force
    }
}
Copy-Item (Join-Path $racine "icones") "$c\icones" -Recurse -Force
if (Test-Path (Join-Path $racine "fiche_flet")) {
    Copy-Item (Join-Path $racine "fiche_flet") "$c\fiche_flet" -Recurse -Force
}
Copy-Item (Join-Path $racine "rainmeter\Fiches-Revision") "$c\rainmeter\Fiches-Revision" -Recurse -Force
Copy-Item (Join-Path $racine "installateur") "$c\installateur" -Recurse -Force

# roues hors ligne si preparees (voir LISEZMOI)
if (Test-Path (Join-Path $racine "installateur\wheels")) {
    Copy-Item (Join-Path $racine "installateur\wheels") "$c\installateur\wheels" -Recurse -Force
}

$zip = Join-Path $racine "Fiches-Revision-standalone.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path "$dest\Fiches-Revision" -DestinationPath $zip
Write-Host "Paquet cree : $zip"
