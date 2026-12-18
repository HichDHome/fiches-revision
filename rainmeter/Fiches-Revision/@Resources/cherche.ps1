# Recherche Wikipedia depuis le panneau Fiches-Revision.
# Le clic sur le champ ouvre une boite de saisie ; le script interroge
# l'API Wikipedia puis ecrit resultats.inc (variables lues par le skin,
# qui se recharge automatiquement quand le fichier change).
# Usage direct possible : .\cherche.ps1 -terme "synapse" (sans dialogue).
param(
    [string]$current = "neurotransmetteur",
    [string]$terme = ""
)

if (-not $terme) {
    Add-Type -AssemblyName Microsoft.VisualBasic
    $t = [Microsoft.VisualBasic.Interaction]::InputBox("Terme a chercher sur Wikipedia :", "Recherche Fiches-Revision", $current)
} else {
    $t = $terme
}
if ($t -ne $null) {
    $t = $t.Trim().Replace('"', "'")
    if ($t.Length -gt 0) {
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            $enc = [uri]::EscapeDataString($t)
            $api = "https://fr.wikipedia.org/w/api.php?action=query&list=search&srsearch=$enc&format=json&srlimit=3&utf8=1"
            $headers = @{ 'User-Agent' = 'Fiches-RevisionPanel/1.0 (panneau de fiches, usage local)' }
            $rep = Invoke-RestMethod -Uri $api -Headers $headers -TimeoutSec 10
            $lignes = @('[Variables]')
            for ($i = 0; $i -lt 3; $i++) {
                $titre = ''
                $url = ''
                if ($i -lt $rep.query.search.Count) {
                    $titre = $rep.query.search[$i].title.Replace('"', "'")
                    $url = 'https://fr.wikipedia.org/wiki/' + [uri]::EscapeDataString($rep.query.search[$i].title)
                }
                $lignes += ('Titre' + ($i + 1) + '="' + $titre + '"')
                $lignes += ('Titre' + ($i + 1) + 'Url="' + $url + '"')
            }
            $contenu = ($lignes -join "`r`n") + "`r`n"
            $fichier = Join-Path $PSScriptRoot "resultats.inc"
            [IO.File]::WriteAllText($fichier, $contenu, (New-Object System.Text.UnicodeEncoding($false, $true)))
        } catch {
            Add-Type -AssemblyName PresentationFramework
            [System.Windows.MessageBox]::Show("Recherche impossible : " + $_.Exception.Message, "Fiches-Revision") | Out-Null
        }
    }
}
