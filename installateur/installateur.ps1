# Installeur standalone Fiches-Revision — installateur.ps1
# Application genenerique de fiches de revision + Encyclo (glossaire appris).
# Independent de tout systeme externe : aucune dependance a Ziskbit.
#
# Usage (PowerShell) :
#   powershell -ExecutionPolicy Bypass -File installateur\installateur.ps1
# Options :
#   -AvecRainmeter      installe Rainmeter s'il est absent (telechargement officiel)
#   -SansRaccourcis     ne cree pas les raccourcis
#   -DossierApp <path>  dossier d'installation personnalise
#   -DossierTest <path> installe dans un dossier temporaire (tests, sans raccourcis)

param(
    [switch]$AvecRainmeter,
    [switch]$SansRaccourcis,
    [string]$DossierApp = "",
    [string]$DossierTest = ""
)

$ErrorActionPreference = "Stop"
$racine = Split-Path -Parent $PSScriptRoot     # racine du depot
if (-not (Test-Path (Join-Path $racine "interface.py"))) {
    $racine = $PSScriptRoot }                   # paquet ZIP : tout au meme niveau

function Log($msg) { Write-Host "[Fiches-Revision] $msg" }

# ---------------------------------------------------------------- 1. Python
function TrouverPython {
    # python deja disponible ?
    foreach ($cmd in @("python", "py")) {
        try {
            $v = & $cmd -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
            if ($LASTEXITCODE -eq 0 -and $v) {
                $ok = & $cmd -c "import tkinter" 2>$null
                if ($LASTEXITCODE -eq 0) { return $cmd }
            }
        } catch {}
    }
    return $null
}

$python = TrouverPython
if (-not $python) {
    Log "Python 3 introuvable (ou sans tkinter) — installation silencieuse..."
    $pyInst = Join-Path $env:TEMP "python-installer.exe"
    $url = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
    Log "Telechargement de Python 3.12.10 (python.org)..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $url -OutFile $pyInst -UseBasicParsing
    Start-Process -FilePath $pyInst -Wait -ArgumentList @(
        "/quiet", "InstallAllUsers=0", "PrependPath=1",
        "Include_tcltk=1", "Include_pip=1", "Include_launcher=1")
    Remove-Item $pyInst -ErrorAction SilentlyContinue
    $python = TrouverPython
    if (-not $python) { throw "Python n'a pas pu etre installe. Relancez apres reconnexion." }
}
$ver = & $python -c "import sys; print('%d.%d' % sys.version_info[:2])"
Log "Python $ver detecte : $python"

# ------------------------------------------------------- 2. Dependances
$wheels = Join-Path $PSScriptRoot "wheels"
$pyExe = if ($python -eq "py") { "py -3" } else { $python }
Log "Installation des dependances (pymupdf, python-docx, pypdf, pywin32)..."
if (Test-Path $wheels) {
    Log "  depuis les roues locales (hors ligne)..."
    & $python -m pip install --no-index --find-links "$wheels" `
        pymupdf python-docx pypdf pywin32 2>&1 | Out-Null
} else {
    Log "  depuis PyPI (connexion requise, une seule fois)..."
    & $python -m pip install --quiet -r (Join-Path $racine "requirements.txt")
}
if ($LASTEXITCODE -ne 0) { throw "Echec de l'installation des dependances." }

# ------------------------------------------------- 3. Copie de l'application
$dossierApp = if ($DossierTest) { $DossierTest }
              elseif ($DossierApp) { $DossierApp }
              else { Join-Path $env:LOCALAPPDATA "Fiches-Revision\app" }
Log "Installation de l'application dans $dossierApp"
New-Item -ItemType Directory -Force -Path $dossierApp | Out-Null

$fichiers = @(
    "interface.py", "fiche_gui.py", "memoire.py", "parametres.py", "analyser_cours.py",
    "lire_documents.py", "generateur_docx.py", "apprendre_wiki.py",
    "extraire_texte.py", "glossaire_gui.py", "icones.py", "generer_icones.py",
    "recherche.py",
    "sources.json", "requirements.txt", "LISEZMOI.md")
# paquet fiche_flet (interface Flet, aperçu live)
$srcFlet = Join-Path $racine "fiche_flet"
if (Test-Path $srcFlet) { Copy-Item $srcFlet (Join-Path $dossierApp "fiche_flet") -Recurse -Force }
foreach ($f in $fichiers) {
    $src = Join-Path $racine $f
    if (Test-Path $src) { Copy-Item $src $dossierApp -Force }
}
# icones
$srcIcones = Join-Path $racine "icones"
if (Test-Path $srcIcones) {
    Copy-Item $srcIcones (Join-Path $dossierApp "icones") -Recurse -Force
}
# memoriser le chemin de l'appli (pour les scripts du skin)
Set-Content -Path (Join-Path $env:LOCALAPPDATA "Fiches-Revision\chemin_app.txt") `
    -Value $dossierApp -Encoding UTF8

# ------------------------------------------------------------- 4. Le skin
$docs = [Environment]::GetFolderPath("MyDocuments")
# en mode test, le skin va dans le dossier test (jamais dans le vrai Rainmeter)
$skinCible = if ($DossierTest) { Join-Path $DossierTest "rainmeter\Skins\Fiches-Revision" }
             else { Join-Path $docs "Rainmeter\Skins\Fiches-Revision" }
$skinSrc = Join-Path $racine "rainmeter\Fiches-Revision"
if (Test-Path $skinSrc) {
    Log "Installation du skin Rainmeter dans $skinCible"
    New-Item -ItemType Directory -Force -Path $skinCible | Out-Null
    Copy-Item "$skinSrc\*" $skinCible -Recurse -Force
    # chemin de l'appli lisible par les scripts du skin
    $res = Join-Path $skinCible "@Resources"
    if (Test-Path $res) {
        Set-Content -Path (Join-Path $res "chemin_app.txt") `
            -Value $dossierApp -Encoding UTF8
    }
}

# ------------------------------------------------------- 5. Rainmeter (option)
function RainmeterInstalle {
    return (Test-Path "$env:ProgramW6432\Rainmeter\Rainmeter.exe") -or
           (Test-Path "$env:ProgramFiles\Rainmeter\Rainmeter.exe")
}
$avecRm = $AvecRainmeter
if (-not $DossierTest -and -not $AvecRainmeter) {
    if (RainmeterInstalle) {
        Log "Rainmeter deja installe : le skin sera charge directement."
    } else {
        $rep = Read-Host "Rainmeter n'est pas installe (panneau de bureau). L'installer maintenant ? [o/N]"
        $avecRm = ($rep -match "^[oOyY]")
    }
}
if ($avecRm -and -not (RainmeterInstalle)) {
    # Rainmeter est OPTIONNEL : aucun échec ici ne doit bloquer l'application.
    $rmInst = Join-Path $env:TEMP "Rainmeter-installer.exe"
    $ok = $false
    try {
        Log "Telechargement de Rainmeter (GitHub, release officielle)..."
        $ProgressPreference = 'SilentlyContinue'
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $rel = Invoke-RestMethod -Uri "https://api.github.com/repos/rainmeter/rainmeter/releases/latest" `
            -UseBasicParsing -TimeoutSec 30
        $url = ($rel.assets | Where-Object { $_.name -match '^Rainmeter-.*\.exe$' } |
                Select-Object -First 1).browser_download_url
        if (-not $url) { throw "aucun installeur dans la release" }
        Invoke-WebRequest -Uri $url -OutFile $rmInst -UseBasicParsing -TimeoutSec 300
        $ok = $true
    } catch {
        Log "  GitHub indisponible ($($_.Exception.Message)) — essai site officiel..."
        try {
            Invoke-WebRequest -Uri "https://www.rainmeter.net/release/latest" `
                -OutFile $rmInst -UseBasicParsing -MaximumRedirection 5 -TimeoutSec 300
            $ok = $true
        } catch {
            Log "Rainmeter : telechargement impossible ($($_.Exception.Message))."
        }
    }
    if ($ok -and (Test-Path $rmInst)) {
        try {
            # verifier que c'est un vrai executable (signature MZ), pas une page d'erreur
            $fs = [System.IO.File]::OpenRead($rmInst)
            $b = New-Object byte[] 2; $null = $fs.Read($b, 0, 2); $fs.Close()
            if ([System.Text.Encoding]::ASCII.GetString($b) -eq "MZ") {
                Log "Installation silencieuse de Rainmeter..."
                Start-Process -FilePath $rmInst -Wait -ArgumentList "/S", "/SKIPDOTNET"
                if (RainmeterInstalle) { Log "Rainmeter installe." }
                else { Log "Rainmeter : installation a verifier manuellement." }
            } else {
                Log "Rainmeter : fichier telecharge invalide — passe (facultatif)."
            }
        } catch {
            Log "Rainmeter : installation echouee ($($_.Exception.Message)) — passe (facultatif)."
        }
        Remove-Item $rmInst -ErrorAction SilentlyContinue
    } else {
        Log "Rainmeter non installe — l'application fonctionne parfaitement sans."
    }
}
# charger le skin si Rainmeter tourne
if (RainmeterInstalle) {
    $rm = "$env:ProgramW6432\Rainmeter\Rainmeter.exe"
    if (-not (Test-Path $rm)) { $rm = "$env:ProgramFiles\Rainmeter\Rainmeter.exe" }
    try {
        & $rm "!ActivateConfig" "Fiches-Revision" "Fiches-Revision.ini" 2>$null
    } catch {}
}

# --------------------------------------------------------- 6. Raccourcis
if (-not $SansRaccourcis -and -not $DossierTest) {
    $pyw = Join-Path (Split-Path -Parent ((& $python -c "import sys; print(sys.executable)"))) "pythonw.exe"
    if (-not (Test-Path $pyw)) { $pyw = & $python -c "import sys; print(sys.executable)" }
    $cible = "$pyw `"$dossierApp\interface.py`""
    $wsh = New-Object -ComObject WScript.Shell
    foreach ($lieu in @(
        [Environment]::GetFolderPath("Desktop"),
        (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))) {
        $lnk = $wsh.CreateShortcut((Join-Path $lieu "Fiches-Révision.lnk"))
        $lnk.TargetPath = $pyw
        $lnk.Arguments = "`"$dossierApp\interface.py`""
        $lnk.WorkingDirectory = $dossierApp
        $lnk.IconLocation = Join-Path $dossierApp "icones\psi.png,0"
        $lnk.Description = "Fiches-Révision — fiches de revision + Encyclo"
        $lnk.Save()
    }
    Log "Raccourcis crees (Bureau + Menu Demarrer)."
}

# ------------------------------------------------------------- 7. Fini
Log "Installation terminee !"
if (-not $DossierTest) {
    $lancer = Read-Host "Lancer Fiches-Révision maintenant ? [O/n]"
    if ($lancer -notmatch "^[nN]") {
        Start-Process -FilePath $python `
            -ArgumentList "`"$dossierApp\interface.py`"" `
            -WorkingDirectory $dossierApp
    }
}
Log "Nourrissez votre Encyclo : choisissez vos documents, l'application apprend."
