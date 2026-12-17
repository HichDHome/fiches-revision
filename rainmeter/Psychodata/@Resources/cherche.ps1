# Recherche Wikipedia depuis le panneau Psychodata.
# Appele par le clic sur le champ : ouvre une boite de saisie, puis ecrit
# le terme dans recherche.txt et incremente compteur.txt ; le skin surveille
# le compteur et lance la recherche tout seul.
param([string]$current = "neurotransmetteur")

Add-Type -AssemblyName Microsoft.VisualBasic
$t = [Microsoft.VisualBasic.Interaction]::InputBox("Terme a chercher sur Wikipedia :", "Recherche Psychodata", $current)
if ($t -ne $null) {
    $t = $t.Trim().Replace('"', '')
    if ($t.Length -gt 0) {
        $dossier = $PSScriptRoot
        $fichier = Join-Path $dossier "recherche.txt"
        $fCompteur = Join-Path $dossier "compteur.txt"
        $n = 0
        if (Test-Path $fCompteur) {
            $n = [int](Get-Content $fCompteur -Raw -ErrorAction SilentlyContinue)
        }
        $n = $n + 1
        [IO.File]::WriteAllText($fichier, $t, (New-Object System.Text.UTF8Encoding($false)))
        [IO.File]::WriteAllText($fCompteur, "$n", (New-Object System.Text.UTF8Encoding($false)))
    }
}
