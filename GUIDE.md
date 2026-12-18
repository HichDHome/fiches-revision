# Guide Fiches-Révision — comprendre et utiliser l'application

> **Fiches-Révision** est une application **générique** de fiches de révision :
> elle transforme tes documents de cours (PDF, Word, OneNote, texte) en fiches
> A4 paysage (2 pages : recto/verso côte à côte, fichiers Word modifiables),
> apprend au fil des générations via son « Encyclo » (glossaire évolutif),
> interroge des sources ouvertes (Wikipédia, OpenAlex, PubMed…), et affiche
> tes stats sur le bureau via un panneau Rainmeter.
>
> C'est **toi** qui choisis la discipline : psychologie, administration
> systèmes et réseaux, droit, médecine… L'application ne pré-suppose rien.

---

## 1. L'idée générale

```
Documents de cours ──► texte extrait ──► fiche JSON ──► .docx A4 paysage
(PDF, Word, OneNote,      (OCR auto si      (formulaire     (2 pages :
 texte — plusieurs          PDF scanné)       visuel)         recto | verso)
 à la fois)                    │                │
                               ▼                ▼
                          MÉMOIRE (apprentissage persistant)
                               │
        ┌──────────────────────┼──────────────────────┐
        ▼                      ▼                      ▼
  glossaire cumulé       suggestion de police     panneau Rainmeter
  (définitions,          (la bonne taille du      (stats + recherche
  concepts, auteurs)     premier coup)            Wikipédia en direct)
```

Chaque fiche générée **enrichit la mémoire** : plus tu génères, plus le
système est pertinent (définitions confirmées, police adaptée d'entrée de
jeu, glossaire consultable).

---

## 2. Installation

### Utilisateur final (paquet standalone)

1. Dézippe le paquet `Fiches-Revision-standalone.zip` où tu veux.
2. Double-clique sur `installateur\Installer-Fiches-Revision.bat`.
3. L'installeur s'occupe de tout :
   - installe Python s'il manque (silencieux) ;
   - installe les dépendances (roues locales si présentes dans
     `installateur\wheels\`, sinon depuis PyPI — connexion requise une fois) ;
   - copie l'application dans `%LOCALAPPDATA%\Fiches-Revision\app` ;
   - installe le skin Rainmeter dans `Documents\Rainmeter\Skins\Fiches-Revision` ;
   - propose d'installer Rainmeter s'il est absent ;
   - crée les raccourcis Bureau + Menu Démarrer, puis lance l'appli.

### Au premier lancement

1. L'appli te demande **ta discipline** (ex. « Administration systèmes et
   réseaux »). Elle devient ton UE de travail (modifiable ensuite).
2. Elle te propose un **nom personnalisé** pour l'application (vide = garder
   « Fiches-Révision »).

Ensuite : nourris ton Encyclo. C'est tout.

---

## 3. Le cycle complet, étape par étape

### Étape 1 — Charger tes documents (onglet « Fiche »)

L'extraction est **intégrée à l'onglet Fiche** : pas d'onglet séparé.

1. Clique **Choisir des documents…** — tu peux sélectionner **plusieurs
   documents à la fois** (PDF, Word `.docx`/`.doc`, OneNote `.one`,
   texte `.txt`/`.md`) : ils seront fusionnés en **une seule fiche**.
2. Un PDF scanné sans texte ? L'OCR se déclenche **automatiquement**
   (Tesseract français) — la barre de statut affiche « OCR page x/y… »
   (~1 s par page).
3. Coche ce que l'analyse doit repérer : notions, définitions, théories,
   auteurs, courants.
4. Clique **Extraire et remplir la fiche** : le formulaire se remplit seul
   (l'en-tête — N° CM, UE, titre — est même détecté dans le document).
   **Voir / enregistrer le texte** garde l'extraction brute si besoin.

### Étape 2 — Compléter (bouton Wikipédia)

**Compléter depuis Wikipédia (cases vides ou vagues)** : remplit les
Définitions, l'Objet des théories et l'Apport des auteurs/courants restés
vides ou trop vagues (connexion requise). Vérifie toujours le résultat.

### Étape 3 — Ajuster la fiche

1. Vérifie **titre**, **sous-titre** et **UE** (elle classe automatiquement
   les connaissances de la fiche dans la mémoire).
2. Complète les **repères** (N° CM/Séance…).
3. Dans la liste des sections, **Ajouter** (ou double-clic pour éditer) :
   tu choisis la face (recto/verso), le type (liste, tableau, texte,
   ▲ attention), le titre et le contenu — pour une liste, une ligne = un
   point « Terme : détail » ; pour un tableau, les colonnes puis les lignes,
   cellules séparées par ` | `.
4. Les boutons **▲ / ▼** réordonnent les sections (le numéro pilote la
   couleur).

### Étape 4 — Générer

**Générer la fiche .docx** : le fichier est créé **et sauvegardé
automatiquement** en `.docx` + `.json` (source réutilisable) dans le dossier
des fiches. La mémoire est mise à jour dans la foulée (glossaire, densité,
police). Si le .docx est ouvert dans Word au moment de la régénération, un
nom « (2).docx » est utilisé pour ne rien perdre.

Besoin d'un réglage fin ? L'onglet **« JSON (avancé) »** édite le même
contenu en JSON brut (bouton **Appliquer** pour reporter dans le formulaire).

### Étape 5 — Retrouver tes fiches (onglet « Fiches »)

La liste de toutes les fiches générées : **Actualiser**, **Ouvrir dans
Word** (ou double-clic), **Ouvrir le JSON dans l'éditeur** pour modifier et
régénérer, **Ouvrir le dossier**, **Supprimer**.

### Étape 6 — Imprimer

Le .docx fait exactement **2 pages A4 paysage** : le recto en colonne de
gauche, le verso en colonne de droite. Dans Word :
`Impression → recto verso` → une feuille A4 paysage = la fiche complète.

---

## 4. Anatomie d'une fiche JSON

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

### Code couleur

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

## 5. L'onglet « Éditeur UE » — le classeur de connaissances

C'est là que la mémoire s'organise et se nourrit :

- **Unités d'enseignement** : crée tes UE. Tout ce que le système apprend
  est classé dedans.
- **Tableau des entrées** : pour l'UE sélectionnée, toutes les définitions,
  concepts et auteurs, avec leur nombre d'occurrences et leur origine.
- **Reclasser / supprimer** : sélectionne une ligne et déplace-la vers une
  autre UE, change son type, ou supprime-la (contrôle qualité).
- **Injecter une ressource** : ajoute toi-même une définition, un concept ou
  un auteur. Le bouton **Rechercher dans les sources ouvertes** préremplit la
  définition depuis Wikipédia — vérifie, corrige, puis **Injecter**.

---

## 6. La mémoire — ce que le système « apprend »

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
%LOCALAPPDATA%\Fiches-Revision\memoire_fiches.json   ← la base d'apprentissage
%LOCALAPPDATA%\Fiches-Revision\parametres.json       ← dossiers, UE, préférences
```

> Venais-tu d'une version antérieure ? Le dossier `%LOCALAPPDATA%\Psychodata`
> est **migré automatiquement** au premier lancement (l'ancien dossier est
> conservé en secours).

En ligne de commande :

```bash
python memoire.py --stats              # ce que le système a appris
python memoire.py --glossaire          # le glossaire cumulé
python memoire.py --glossaire synapse  # une entrée précise
python parametres.py --dossier "D:\Mes\Fiches"
```

---

## 7. L'onglet « Recherche » — les sources ouvertes

Le moteur (`recherche.py` + `sources.json`) interroge des bases libres :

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

En ligne de commande :

```bash
python recherche.py "effet Stroop"            # toutes les sources actives
python recherche.py "dopamine" -s pubmed,hal  # sources précises
python recherche.py --lister                  # sources disponibles
```

---

## 8. Le panneau Rainmeter

Le panneau de bureau (`Documents\Rainmeter\Skins\Fiches-Revision`) reprend
l'esthétique de ton skin principal :

- **carte Mémoire** : fiches, termes, confirmations, auteurs — bouton
  « Mettre à jour » (recharge les stats) et « **Nouvelle fiche ›** » (ouvre
  l'interface directement) ;
- **carte Recherche** : clique le champ, tape, Entrée — 3 résultats Wikipédia
  cliquables (ils s'ouvrent dans ton navigateur) ;
- **Glossaire appris** : les 8 dernières définitions les plus confirmées ;
- **Outils rapides** : interface complète, dossier des fiches, rechargement.

L'installeur standalone installe et active le skin. À partir du dépôt :
copier `rainmeter/Fiches-Revision/` dans `Documents\Rainmeter\Skins\`.

---

## 9. Arborescence du projet

```
fiches-revision/
├── interface.py               ← l'application (GUI, 6 onglets)  [python interface.py]
├── lire_documents.py          ← PDF (OCR), Word, OneNote, texte → texte brut
├── analyser_cours.py          ← texte → sections de fiche (en-tête auto)
├── generateur_docx.py         ← JSON → .docx A4 paysage (code couleur inclus)
├── memoire.py                 ← l'apprentissage persistant
├── parametres.py              ← dossiers et préférences (local)
├── recherche.py               ← moteur de sources ouvertes
├── sources.json               ← registre des sources (actif/inactif)
├── glossaire_gui.py           ← fenêtre Glossaire autonome
├── apprendre_wiki.py          ← apprend un article Wikipédia dans l'Encyclo
├── icones.py                  ← personnalisation (nom de l'appli, icônes)
├── extraire_texte.py          ← extraction PDF en CLI
├── installateur/              ← installeur standalone + paquet ZIP
├── rainmeter/Fiches-Revision/ ← le skin (Stats.inc fourni vide)
├── README.md                  ← vue technique
└── GUIDE.md                   ← ce guide
```

---

## 10. Dépannage

| Symptôme | Cause / solution |
|---|---|
| « Permission denied » en générant | le .docx est ouvert dans Word : ferme-le, ou laisse faire — l'appli enregistre alors sous « (2).docx ». |
| La recherche du panneau ne renvoie rien | Wikipédia exige un User-Agent ; le skin doit contenir `UserAgent=` dans les mesures `MeasureWiki*`. Vérifier le log `AppData\Roaming\Rainmeter\Rainmeter.log`. |
| Le panneau affiche des valeurs périmées | bouton « Mettre à jour », ou `python memoire.py --stats` puis rechargement. |
| PDF scanné sans texte (l'extraction reste vide) | L'OCR se déclenche **automatiquement** (Tesseract français) — la barre de statut affiche « OCR page x/y… ». Compte ~1 s par page. |
| « Compléter depuis Wikipédia » ne remplit rien | limite de débit de Wikipédia (429) : l'appli réessaie déjà 3 fois avec pauses ; attends ~30 s et relance. Les homonymies ambiguës sont laissées vides exprès. |
| La fiche déborde / texte trop petit | laisse la police en « auto » (suggestion mémoire), ou ajuste d'un cran (`--police 6.0`). |
| Définitions divergentes signalées | deux fiches donnent deux formulations : compare dans l'onglet Mémoire (« Voir ») et corrige la fiche ou supprime l'entrée dans l'Éditeur UE. |
| Rainmeter désactivé après édition d'un .ini | toujours arrêter Rainmeter avant d'éditer ses fichiers : `taskkill /IM Rainmeter.exe /F` → édition → relance. |
| Désinstallation propre | `powershell -ExecutionPolicy Bypass -File installateur\desinstalleur.ps1` (ajouter `-Purge` pour supprimer aussi la mémoire). |

---

## 11. Confidentialité — la règle d'or

Le contenu des cours et des documents est **sous copyright** : il ne quitte
jamais ta machine (seules les requêtes de définitions partent vers
Wikipédia et les sources ouvertes, sans jamais envoyer tes documents).

- Le dépôt git ne contient **que du code** — le `.gitignore` bloque par
  défaut tout ce qui est dérivé des cours (`*.json` sauf sources, `*.docx`,
  `*.pdf`, `distribution/`, le ZIP…).
- La base mémoire et les paramètres vivent dans
  `%LOCALAPPDATA%\Fiches-Revision\`, **hors du dépôt**.
- Le skin versionné contient un `Stats.inc` **vide** ; il se remplit
  localement à chaque fiche.
