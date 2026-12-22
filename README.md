# Fiches-Révision

Application de fiches de révision **générique** : chaque utilisateur choisit
sa discipline et l’alimente avec ses propres documents de cours.

Interface **Flet** sombre inspirée du panneau de bureau Ziskbit, avec trois
vues : **Fiche**, **Encyclo**, **UE**. L’aperçu de la fiche reste un rendu
**papier clair fidèle au .docx** (recto/verso, bandes de sections colorées).

## Fonctionnalités

- **Identité visuelle unifiée** : bandeaux dégradés partagés, badges lisibles,
  cartes harmonisées et hiérarchie de boutons commune aux vues Fiche, Encyclo et UE.
- Extraction de plusieurs documents (PDF, Word, OneNote, texte), avec
  **miniatures nommées** et **double-clic pour ouvrir** le document.
- Éditeur de catégories : titre, couleur du bandeau, type, face, numéro,
  suppression avec confirmation, déplacement de lignes entre catégories.
- **Compléter la fiche** : remplit les cases vides ou vagues, d’abord depuis
  l’Encyclo puis Wikipédia.
- **Scanner avec Wikipédia** : parcourt les définitions et explications
  fournies pour produire de la data dans l’Encyclo (entrées, variantes,
  auteurs, UE).
- **Extracteur adaptatif** : lexique psychologique documenté, priorisation des
  notions, exclusion des artefacts et des contenus clairement hors sujet,
  avec conservation des termes ambigus.
- **Portail:Psychologie** : repli Wikipédia orienté psychologie, cache local
  de 24 h et fonctionnement hors ligne avec cache.
- **Apprentissage local** : les entrées conservées, exclues, renommées ou
  réattribuées dans l’Encyclo affinent les prochaines extractions, toujours
  avec confirmation humaine.
- **Base psychologie injectable** : le bouton « Base psychologie » de
  l’Encyclo ajoute les notions de départ sans doublon ni écrasement ; le
  même lexique alimente le modèle d’extraction des fiches.
- **Progression de révision** : les QCM priorisent les notions à revoir, puis
  les non vus ; deux réussites consécutives marquent une notion acquise.
- **Export PDF** : le bouton « Exporter en PDF » régénère le DOCX à jour puis
  le convertit avec Word ou LibreOffice, sans écraser les exports précédents.
- Alternatives Wikipédia ligne par ligne : suggestions d’articles,
  collage direct d’un lien, années de naissance/mort dans le titre des
  personnalités et dates retirées du texte.
- Glossaire : multi-sélection, modification, suppression groupée, nettoyage
  des entrées vides.
- **Sauvegarde automatique** à chaque modification (fichier temporaire puis
  remplacement, backups), validation/migration des fiches JSON.
- Rainmeter est **abandonné** : le panneau de bureau Ziskbit est l’interface
  de bureau de référence.

## Lancement

```bash
python fiche_gui.py          # interface Flet (vues Fiche / Encyclo / UE)
python fiche_gui.py --vue encyclo
```

## Tests

Tests headless isolés (aucune donnée utilisateur, aucun réseau) :

```bash
python tests/run_tests.py
```

## Structure

- `fiche_flet/` : interface Flet (application, éditeur, aperçu, Encyclo, UE,
  miniatures, validation JSON, thème) ;
- modules à la racine : extraction, génération Word, mémoire, Wikipédia,
  scanner, suggestions, base psychologique et progression de révision ;
- `tests/` : suite de tests headless versionnée.
- `docs/intelligence_extraction.md` : règles de pertinence, sources du
  Portail:Psychologie, apprentissage adaptatif et limites.
- `docs/export_pdf.md` : conversion Word/LibreOffice et sécurité des exports.
