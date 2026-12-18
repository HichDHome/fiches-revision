# Guide Fiches-Révision — comprendre et utiliser l'application

> **Fiches-Révision** transforme tes PDF de cours en fiches de révision A5
> recto/verso (fichiers Word modifiables), apprend au fil des générations,
> interroge des sources ouvertes en psychologie, et affiche tout ça sur ton
> bureau via un panneau Rainmeter.

---

## 1. L'idée générale

```
PDF de cours ──► texte extrait ──► fiche JSON ──► .docx A5 (2 pages)
                                      │
                                      ▼
                                 MÉMOIRE (apprentissage)
                                      │
        ┌─────────────────────────────┼─────────────────────────┐
        ▼                             ▼                         ▼
  glossaire cumulé            suggestion de police       panneau Rainmeter
  (définitions, concepts,     (la bonne taille du        (stats + recherche
  auteurs) classés par UE     premier coup)              Wikipedia en direct)
```

Chaque fiche générée **enrichit la mémoire** : plus tu génères, plus le
système est pertinent (définitions confirmées, police adaptée d'entrée de
jeu, glossaire consultable).

---

## 2. Le cycle complet, étape par étape

### Étape 1 — Extraire le texte du PDF (onglet « Cours (PDF) »)
1. Clique **Choisir un PDF de cours…**
2. Le texte apparaît ; clique **Enregistrer le texte (.txt)** — il va dans le
   dossier des cours (configurable dans l'onglet Éditeur UE → Options).

### Étape 2 — Créer la fiche (onglet « Fiche »)
L'onglet « Fiche » est un **formulaire** : tu n'as jamais besoin de toucher au JSON.
1. Remplis le **titre**, le **sous-titre** et choisis l'**UE**.
2. Complète les 3 lignes de **méta** (Matière, N° CM/Séance, Thème abordé).
3. Dans la liste des sections, clique **Ajouter** (ou double-clic pour éditer) :
   la fenêtre d'édition te laisse choisir la face (recto/verso), le type
   (liste, tableau, texte, ▲ attention), le titre et le contenu — pour une
   liste, une ligne = un point « Terme : détail » ; pour un tableau, les
   colonnes puis les lignes, cellules séparées par ` | `.
4. Les boutons **▲ / ▼** réordonnent les sections (le numéro pilote la couleur).
5. **Générer la fiche .docx** directement, ou **Enregistrer le JSON** pour garder
   un fichier réutilisable.
6. Besoin d'un réglage fin ? L'onglet **« JSON (avancé) »** montre et édite le
   même contenu en JSON brut (bouton **Appliquer** pour reporter tes
   modifications dans le formulaire).

### Étape 3 — Imprimer
Le .docx fait exactement **2 pages** (recto / verso). Dans Word :
`Impression → 2 pages par feuille (A4 paysage) + recto verso` → tu découpes
et obtiens ta fiche A5.

---

## 3. Anatomie d'une fiche JSON

```jsonc
{
  "titre": "CM N°2 — Psychopathologie",          // bandeau du haut (bleu nuit)
  "sous_titre": "Histoire de la psychiatrie…",
  "ue": "Psychopathologie",                      // classement dans la mémoire
  "meta": { "Matière": "…", "N° CM / Séance": "…" },  // encadré gris-bleu

  "recto": [ /* sections 1 à 4 */ ],
  "verso": [ /* sections 5 à 8 + attention */ ]
}
```

### Types de sections

| Type | Contenu | Rendu |
|---|---|---|
| `"liste"` | `"items": ["…", {"terme": "…", "detail": "…"}]` | puces colorées (terme en gras) |
| `"table"` | `"colonnes": [...], "lignes": [[...], ...]` | en-tête coloré texte blanc, grille fine |
| `"texte"` | `"paragraphes": [...]` | paragraphes simples |
| `"attention"` | `"texte": "…"` | triangle rouge + corps italique (en fin de verso) |

### Code couleur (celui du modèle CM2 Psychopatho)

| N° | Couleur | Usage typique |
|---|---|---|
| 1 | 🟤 brun `7B4A21` | concepts et notions clés |
| 2 | 🔴 rouge `C01E2D` | définitions |
| 3 | 🟢 vert `2E7D32` | auteurs & figures |
| 4 | 🔵 bleu `1F6FCB` | dates importantes |
| 5 | 🔵 bleu `1F6FCB` | schémas (processus) |
| 6 | 🟣 violet `711CA8` | schémas (étapes) |
| 7 | 🔴 rouge `C01E2D` | structure / étude de cas |
| 8 | 🟠 orange `E86A17` | précautions & pièges |

Chaque section accepte aussi `"note": "…"` (légende italique grise sous un
tableau) et `"largeurs": [0.3, 0.7]` (répartition des colonnes).

---

## 4. L'onglet « Éditeur UE » — le classeur de connaissances

C'est là que la mémoire s'organise et se nourrit :

- **Unités d'enseignement** : crée tes UE (Neurosciences, Psychopathologie…).
  Tout ce que le système apprend est classé dedans.
- **Tableau des entrées** : pour l'UE sélectionnée, toutes les définitions,
  concepts et auteurs, avec leur nombre d'occurrences et leur origine.
- **Reclasser / supprimer** : sélectionne une ligne et déplace-la vers une
  autre UE, change son type, ou supprime-la (contrôle qualité).
- **Injecter une ressource** : ajoute toi-même une définition, un concept ou
  un auteur. Le bouton **Rechercher dans les sources ouvertes** préremplit la
  définition depuis Wikipedia — vérifie, corrige, puis **Injecter**.

---

## 5. La mémoire — ce que le système « apprend »

À chaque génération, `memoire.py` :

1. **extrait** les termes/définitions (tableaux Terme-Définition) et les
   auteurs (tableaux Auteur-Contribution) de la fiche ;
2. **les déduplique** dans le glossaire : une définition retrouvée identique
   est **confirmée** (compteur d'occurrences, fiabilité ↑), une définition
   divergente est signalée (contrôle de cohérence) ;
3. **note la densité** de la fiche et la police qui a « tenu » sur 2 pages —
   la prochaine fiche de densité similaire part directement de la bonne taille ;
4. **classe** le tout dans l'UE de la fiche ;
5. **rafraîchit le panneau Rainmeter** (stats + dernières définitions).

Où vivent les données (tout est local, jamais versionné) :

```
%LOCALAPPDATA%\Fiches-Révision\memoire_fiches-revision.json   ← la base d'apprentissage
%LOCALAPPDATA%\Fiches-Révision\parametres.json           ← dossiers, UE, préférences
```

En ligne de commande :

```bash
python memoire.py --stats              # ce que le système a appris
python memoire.py --glossaire          # le glossaire cumulé
python memoire.py --glossaire synapse  # une entrée précise
python parametres.py --dossier "D:\Mes\Fiches"
```

---

## 6. L'onglet « Fiches-Révision » — les sources ouvertes

Le moteur (`fiches-revision.py` + `sources.json`) interroge des bases libres :

| Source | Contenu | État |
|---|---|---|
| wikipedia_fr | encyclopédie (définitions rapides) | actif |
| wikidata | données structurées | actif |
| openalex | publications scientifiques | actif |
| pubmed | littérature biomédicale | actif |
| hal | archives ouvertes françaises | actif |
| wikipedia_en | version anglaise | inactif (activable) |

Coche/décoche les sources selon le besoin, tape ta requête, Entrée.
Les résultats se retrouvent aussi dans l'éditeur (bouton d'injection).

---

## 7. Le panneau Rainmeter

Le panneau de bureau (`Documents\Rainmeter\Skins\Fiches-Révision`) reprend
l'esthétique de ton skin principal :

- **carte Mémoire** : fiches, termes, confirmations, auteurs — bouton
  « Mettre à jour » (recharge les stats) et « **Nouvelle fiche ›** » (ouvre
  l'interface directement) ;
- **carte Recherche** : clique le champ, tape, Entrée — 3 résultats Wikipedia
  cliquables (ils s'ouvrent dans ton navigateur) ;
- **Glossaire appris** : les 8 dernières définitions les plus confirmées ;
- **Outils rapides** : interface complète, dossier des fiches, rechargement.

Installation à partir du dépôt : copier `rainmeter/Fiches-Révision/` dans
`Documents\Rainmeter\Skins\`.

---

## 8. Arborescence du projet

```
fiches-revision/
├── interface.py          ← l'application (GUI, 6 onglets)   [python interface.py]
├── generateur_docx.py    ← JSON → .docx A5 (code couleur inclus)
├── memoire.py            ← l'apprentissage persistant
├── parametres.py         ← dossiers et préférences (local)
├── fiches-revision.py         ← moteur de sources ouvertes
├── sources.json          ← registre des sources (actif/inactif)
├── extraire_texte.py     ← extraction PDF en CLI
├── rainmeter/Fiches-Révision/ ← le skin (Stats.inc fourni vide)
├── README.md             ← vue technique
└── GUIDE.md              ← ce guide
```

---

## 9. Dépannage

| Symptôme | Cause / solution |
|---|---|
| La recherche du panneau ne renvoie rien | Wikipedia exige un User-Agent ; le skin doit contenir `UserAgent=` dans les mesures `MeasureWiki*` (corrigé en 1.0.1). Vérifier le log `AppData\Roaming\Rainmeter\Rainmeter.log`. |
| Le panneau affiche des valeurs périmées | bouton « Mettre à jour », ou `python memoire.py --stats` puis rechargement. |
| PDF scanné sans texte (l'extraction reste vide) | L'OCR se déclenche **automatiquement** (Tesseract français, installé par le script) — la barre de statut affiche « OCR page x/y… ». Compte ~1 s par page. |
| La fiche déborde sur 3 pages | laisse la police en « auto » (suggestion mémoire), ou baisse d'un cran (`--police 6.0`). |
| Définitions divergentes signalées | deux fiches donnent deux formulations : compare dans l'onglet Mémoire (« Voir ») et corrige la fiche ou supprime l'entrée dans l'Éditeur UE. |
| Rainmeter désactivé après édition d'un .ini | toujours arrêter Rainmeter avant d'éditer ses fichiers : `taskkill /IM Rainmeter.exe /F` → édition → relance. |

---

## 10. Confidentialité — la règle d'or

Le contenu des cours et des PDF est **sous copyright** : il ne quitte jamais
ta machine.

- Le dépôt git ne contient **que du code** — le `.gitignore` bloque par
  défaut tout ce qui est dérivé des cours (`cours*.json`, `*_fiche.docx`,
  `*.pdf`, aperçus…).
- La base mémoire et les paramètres vivent dans
  `%LOCALAPPDATA%\Fiches-Révision\`, **hors du dépôt**.
- Le skin versionné contient un `Stats.inc` **vide** ; il se remplit
  localement à chaque fiche.
