# Fiches-Révision — fiches de révision A5 recto/verso (.docx, modifiable dans Word)

> 📖 **Pour démarrer et comprendre l'application, lis le [GUIDE.md](GUIDE.md)** — cycle complet, édition par UE, mémoire, panneau Rainmeter, dépannage.

## Interface graphique

Lanceur : double-clic sur **Fiches-Révision.bat** (ou `python interface.py`).

4 onglets :
1. **Fiche** — charger/éditer le JSON (bouton « Nouveau (modèle) »), générer
   le .docx (la police est suggérée par la mémoire), ouvrir avec Word
2. **Cours (PDF)** — extraire le texte d'un PDF de cours
3. **Fiches-Révision** — recherche dans les sources ouvertes (cases à cocher)
4. **Mémoire** — glossaire appris, statistiques, historique

---


## Ce que ça produit

Un fichier **.docx de 2 pages A5** :
- **page 1 = recto** de la fiche, **page 2 = verso**
- mise en page fidèle au modèle : bandeaux de section bleu foncé numérotés,
  tableaux à lignes alternées, encadré méta, bandeau rouge « Attention
  particulière »
- **entièrement modifiable dans Word** (texte, tableaux, styles)

Impression : dans Word → Imprimer → **« 2 pages par feuille »** (la feuille
passe automatiquement en A4 paysage) + **recto verso** → chaque feuille A4
donne une fiche A5 recto/verso. Vous pouvez aussi imprimer directement sur
papier A5.

## Utilisation

```bash
python generateur_docx.py exemple_CM2_psychopatho.json -o ma_fiche.docx
python generateur_docx.py ma_fiche.json --police 6.8   # si ça déborde
```

## Format du JSON

Voir `exemple_CM2_psychopatho.json` (exemple complet rempli avec le cours
CM2 Psychopatho). Structure :

```jsonc
{
  "titre": "CM N°2 — Psychopathologie",
  "sous_titre": "...",
  "meta": { "Matière": "...", "N° CM / Séance": "...", "Thème abordé": "..." },
  "recto": [ /* sections 1 à 4 */ ],
  "verso": [ /* sections 5 à 8 + bloc attention */ ]
}
```

Types de sections :

| type       | champs                                   |
|------------|------------------------------------------|
| `liste`    | `items` (textes ou `{terme, detail}`)    |
| `table`    | `colonnes`, `lignes`, `largeurs` optionnel (fractions) |
| `attention`| `texte` (bandeau rouge, fin de verso)    |

## Workflow avec un PDF de cours

1. `python extraire_texte.py mon_cours.pdf` → texte brut
2. Remplir le JSON à partir du texte (à la main, ou demander à l'IA de le
   remplir en respectant le schéma ci-dessus)
3. `python generateur_docx.py ma_fiche.json`
4. Ajuster dans Word si besoin (c'est du .docx, tout est éditable)

## Ajustements utiles

- `--police X` : taille de base du texte (défaut 6.5 ; réduire si ça déborde
  sur une 3e page, augmenter jusqu'à ~7.5 si la fiche est courte)
- couleurs, marges : en tête de `generateur_docx.py` (variables `BAND`,
  `ACCENT`, `MARGIN`...)

## Fichiers

- `generateur_docx.py` — le générateur (JSON → .docx)
- `extraire_texte.py` — PDF de cours → texte brut
- `exemple_CM2_psychopatho.json` — exemple complet (CM2 Psychopatho)
- `CM2_Psychopatho_fiche.docx` — la fiche générée
- `apercu_page1.png` / `apercu_page2.png` — aperçus du rendu

---

## Fiches-Révision : sources ouvertes & apprentissage

### fiches-revision.py — moteur de sources ouvertes

```bash
python fiches-revision.py "dopamine"                     # toutes les sources actives
python fiches-revision.py "effet Stroop" -s wikipedia_fr,pubmed
python fiches-revision.py --lister                       # voir le registre
```

Sources du registre (`sources.json`, extensible — ajoute les tiennes) :

| Source | Type | Contenu |
|---|---|---|
| `wikipedia_fr` | encyclopédie | Définitions et repères (la « base maison ») |
| `wikipedia_en` | encyclopédie | Souvent plus complet en neurosciences (inactif par défaut) |
| `wikidata` | connaissances | Entités structurées, liens entre concepts |
| `openalex` | publications | 250M+ travaux scientifiques indexés, citations |
| `pubmed` | publications | 35M+ références biomédicales, neurosciences & psychiatrie |
| `hal` | publications | Archive ouverte française, thèses et articles francophones |

Autres bases ouvertes envisageables (connecteurs à ajouter dans `fiches-revision.py`) :
OpenEdition/Revues.org, Persée, Theses.fr, OSF, Zenodo, OpenCitations, PhilPapers,
OpenStax (manuels libres). Tout ce qui a une API ouverte peut être branché.

### memoire.py — l'apprentissage entre les fiches

Chaque génération enrichit la base locale `%LOCALAPPDATA%\Fiches-Révision\memoire_fiches-revision.json` — hors du dépôt git, jamais versionnée (contenu dérivé des cours, sous copyright) :

- **glossaire cumulé** : les définitions de chaque fiche sont mémorisées et
  dédupliquées ; une définition retrouvée identique est « confirmée » (fiabilité ↑) ;
  une définition divergente est signalée (contrôle de cohérence)
- **auteurs connus** : cumulés d'une fiche à l'autre
- **suggestion de police** : la densité (caractères) et la police qui a « tenu »
  sur 2 pages sont mémorisées ; la prochaine fiche de densité similaire part
  directement de la bonne taille — plus d'itérations à tâtons
- **journal** : historique des générations

```bash
python memoire.py --stats            # ce que le système a appris
python memoire.py --glossaire        # le glossaire cumulé
python memoire.py --glossaire "synapse"
```

Le générateur enregistre et suggère automatiquement (aucune manipulation) :

```bash
python generateur_docx.py ma_fiche.json
# Mémoire : police suggérée 6.0 (fiches similaires)
# Mémoire : +9 termes, 9 confirmés
```

### parametres.py — préférences et dossiers (local, jamais versionné)

`%LOCALAPPDATA%\Fiches-Révision\parametres.json` : dossier des fiches (JSON + .docx),
dossier des cours extraits, liste des UE, police par défaut. Modifiable dans
l'interface (onglet **Éditeur UE → Options**) ou en CLI :

```bash
python parametres.py --dossier "D:\Mes\Fiches"
```

### Éditeur UE — classer et injecter

L'onglet **Éditeur UE** de l'interface permet de :

- **créer/supprimer des UE** (Unités d'enseignement) ;
- **classer par UE** toutes les entrées de la mémoire : définitions, concepts
  et auteurs importants, avec re-classement et suppression à la souris ;
- **injecter des ressources** manuellement (définition, concept ou auteur
  avec sa contribution) dans une UE donnée ;
- préremplir le formulaire depuis les sources ouvertes (`fiches-revision.resume`,
  ex. résumé Wikipedia) — vérifier puis « Injecter » ;
- **configurer les dossiers** des fiches et des cours extraits.

Les fiches JSON portent un champ `"ue"` : la génération enregistre
automatiquement les connaissances de la fiche dans la bonne UE.

### Bouton « Nouvelle fiche » dans le panneau Rainmeter

La carte Mémoire du skin Fiches-Révision a un second bouton **Nouvelle fiche ›**
(teal) qui ouvre directement l'interface de génération.

## Panneau de bureau Rainmeter « Fiches-Révision »

Fiches-Révision dispose de son propre skin Rainmeter, à l'esthétique du skin principal
(ZiskbitPanel) : panneau clair arrondi, cartes blanches, pastilles teintées,
boutons colorés, police Segoe UI.

**Installation** : copier `rainmeter/Fiches-Révision/` dans `Documents\Rainmeter\Skins\`

- `Fiches-Révision.ini` — le panneau (carte Mémoire, recherche Wikipedia intégrée
  avec résultats cliquables, glossaire appris, outils rapides)
- `@Resources\Variables.inc` — couleurs, taille, requête de recherche par défaut
- `@Resources\Stats.inc` — fourni vide (gabarit UTF-16) ; il est rempli
  localement par `memoire.py` à chaque fiche générée et ne contient jamais
  de données de cours versionnées
- `@Resources\maj_skin.ps1` — recharge les stats puis rafraîchit le skin

**Fonctionnement** : à chaque fiche générée, `generateur_docx.py` → `memoire.py`
met à jour `Stats.inc` et rafraîchit le skin : le panneau affiche en temps réel
le nombre de fiches, de termes, d'auteurs et les dernières définitions apprises.
La recherche Wikipedia se tape directement dans le panneau (Entrée pour valider,
3 résultats cliquables qui s'ouvrent dans le navigateur).

Lancement : Rainmeter → Manage → Fiches-Révision → Load, ou
`python interface.py` (onglet Fiches-Révision) pour l'écosystème complet.
