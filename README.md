# Fiches-Révision — fiches de révision A4 paysage (.docx, modifiables dans Word)

> 📖 **Pour démarrer et comprendre l'application, lis le [GUIDE.md](GUIDE.md)** — installation, cycle complet, mémoire, panneau Rainmeter, dépannage.
>
> Application **générique et standalone** : chaque utilisateur choisit sa
> discipline au premier lancement (psychologie, administration systèmes et
> réseaux, droit…) et l'entraîne avec ses propres documents.

## Interface graphique

Lanceur : raccourci « Fiches-Révision » (installé par l'installeur), ou
`python interface.py`.

6 onglets :

1. **Fiche** — le tout-en-un : choisir ses documents de cours (PDF, Word
   `.docx`/`.doc`, OneNote `.one`, texte — **plusieurs à la fois** pour une
   seule fiche), extraction automatique (OCR si PDF scanné), formulaire de
   fiche, bouton **Compléter depuis Wikipédia** (cases vides ou vagues),
   génération du .docx avec **sauvegarde automatique** (.docx + .json)
2. **JSON (avancé)** — la même fiche en JSON brut, pour un réglage fin
3. **Fiches** — les fiches déjà générées : ouvrir dans Word, rouvrir le JSON
   dans l'éditeur, dossier, suppression
4. **Recherche** — interrogation des sources ouvertes (cases à cocher)
5. **Mémoire** — glossaire appris, statistiques, historique
6. **Éditeur UE** — classeur de connaissances par UE, injection manuelle

Au premier lancement : choix de la **discipline** (devient l'UE de travail)
et personnalisation optionnelle du **nom de l'application**.

---

## Ce que ça produit

Un fichier **.docx de 2 pages A4 paysage** :
- **colonne de gauche = recto**, **colonne de droite = verso**
- mise en page fidèle au modèle : bandeaux de section colorés numérotés,
  tableaux à lignes alternées, encadré méta, bandeau rouge « Attention »
- **entièrement modifiable dans Word** (texte, tableaux, styles)

Impression : dans Word → Imprimer → **recto verso** sur A4 paysage — la
feuille complète EST la fiche.

## Utilisation en ligne de commande

```bash
python interface.py                                  # l'application
python generateur_docx.py ma_fiche.json -o fiche.docx
python generateur_docx.py ma_fiche.json --police 6.8 # si ça déborde
python extraire_texte.py mon_cours.pdf               # PDF → texte brut
python recherche.py "effet Stroop"                   # sources ouvertes
python memoire.py --stats                            # ce que l'appli a appris
```

## Format du JSON

```jsonc
{
  "titre": "CM N°2 — …",
  "sous_titre": "…",
  "ue": "…",                      // classement automatique dans la mémoire
  "meta": { "Matière": "…", "N° CM / Séance": "…", "Thème abordé": "…" },
  "recto": [ /* sections 1 à 4 */ ],
  "verso": [ /* sections 5 à 8 + bloc attention */ ]
}
```

| type        | champs                                                  |
|-------------|---------------------------------------------------------|
| `liste`     | `items` (textes ou `{terme, detail}`)                   |
| `table`     | `colonnes`, `lignes`, `largeurs` optionnel (fractions)  |
| `texte`     | `paragraphes`                                           |
| `attention` | `texte` (bandeau rouge, fin de verso)                   |

Détails du schéma et code couleur : voir [GUIDE.md](GUIDE.md).

---

## Le moteur : sources ouvertes & apprentissage

### recherche.py — moteur de sources ouvertes

```bash
python recherche.py "dopamine"                     # toutes les sources actives
python recherche.py "effet Stroop" -s wikipedia_fr,pubmed
python recherche.py --lister                       # voir le registre
```

Sources du registre (`sources.json`, extensible — ajoute les tiennes) :

| Source | Type | Contenu |
|---|---|---|
| `wikipedia_fr` | encyclopédie | Définitions et repères (la « base maison ») |
| `wikipedia_en` | encyclopédie | Souvent plus complet en sciences (inactif par défaut) |
| `wikidata` | connaissances | Entités structurées, liens entre concepts |
| `openalex` | publications | 250M+ travaux scientifiques indexés, citations |
| `pubmed` | publications | 35M+ références biomédicales |
| `hal` | publications | Archive ouverte française, thèses et articles francophones |

Autres bases ouvertes envisageables (connecteurs à ajouter dans
`recherche.py`) : OpenEdition/Revues.org, Persée, Theses.fr, OSF, Zenodo,
OpenCitations, PhilPapers, OpenStax (manuels libres). Tout ce qui a une API
ouverte peut être branché.

### memoire.py — l'apprentissage entre les fiches

Chaque génération enrichit la base locale
`%LOCALAPPDATA%\Fiches-Revision\memoire_fiches.json` — hors du dépôt git,
jamais versionnée (contenu dérivé des cours, sous copyright) :

- **glossaire cumulé** (« Encyclo ») : les définitions de chaque fiche sont
  mémorisées et dédupliquées ; une définition retrouvée identique est
  « confirmée » (fiabilité ↑) ; une définition divergente est signalée
  (contrôle de cohérence)
- **auteurs connus** : cumulés d'une fiche à l'autre (si la discipline s'y prête)
- **suggestion de police** : la densité (caractères) et la police qui a
  « tenu » sur 2 pages sont mémorisées ; la prochaine fiche de densité
  similaire part directement de la bonne taille
- **journal** : historique des générations

```bash
python memoire.py --stats            # ce que le système a appris
python memoire.py --glossaire        # le glossaire cumulé
python memoire.py --glossaire "synapse"
```

### parametres.py — préférences et dossiers (local, jamais versionné)

`%LOCALAPPDATA%\Fiches-Revision\parametres.json` : discipline choisie,
dossier des fiches (JSON + .docx), dossier des cours extraits, liste des UE,
police par défaut, nom personnalisé de l'appli. Modifiable dans l'interface
(onglet **Éditeur UE → Options**) ou en CLI :

```bash
python parametres.py --dossier "D:\Mes\Fiches"
```

### lire_documents.py — PDF, Word, OneNote

Un seul point d'entrée pour les documents de cours :

- **PDF** (texte natif ou OCR automatique via Tesseract si scanné) ;
- **Word** `.docx` (lecture directe) et `.doc` (via Word COM si installé) ;
- **OneNote** `.one` (via OneNote COM) ;
- **texte** `.txt` / `.md`.

`extraire_plusieurs(...)` fusionne plusieurs documents en un seul texte
source — une fiche unique à partir de plusieurs supports.

---

## Installation standalone

Voir [LISEZMOI.md](LISEZMOI.md) : paquet ZIP + `Installer-Fiches-Revision.bat`
(Python, dépendances, skin Rainmeter, raccourcis — Rainmeter optionnel).

## Panneau de bureau Rainmeter « Fiches-Révision »

Skin à l'esthétique du skin principal : panneau clair arrondi, cartes
blanches, pastilles teintées, boutons colorés, police Segoe UI.

**Installation** : copier `rainmeter/Fiches-Revision/` dans
`Documents\Rainmeter\Skins\` (fait par l'installeur standalone).

- `Fiches-Revision.ini` — le panneau (carte Mémoire, recherche Wikipédia
  intégrée avec résultats cliquables, glossaire appris, outils rapides)
- `@Resources\Variables.inc` — couleurs, taille, requête de recherche par défaut
- `@Resources\Stats.inc` — fourni vide (gabarit UTF-16) ; il est rempli
  localement par `memoire.py` à chaque fiche générée et ne contient jamais
  de données de cours versionnées
- `@Resources\maj_skin.ps1` — recharge les stats puis rafraîchit le skin

**Fonctionnement** : à chaque fiche générée, `generateur_docx.py` →
`memoire.py` met à jour `Stats.inc` et rafraîchit le skin : le panneau
affiche en temps réel le nombre de fiches, de termes, d'auteurs et les
dernières définitions apprises. La recherche Wikipédia se tape directement
dans le panneau (Entrée pour valider, 3 résultats cliquables qui s'ouvrent
dans le navigateur).

Lancement : Rainmeter → Manage → Fiches-Revision → Load, ou
`python interface.py` pour l'écosystème complet.
