# Intelligence de l'extracteur et apprentissage de l'Encyclo

## Principe

L'extracteur ne doit pas seulement copier des lignes : il doit distinguer les
notions utiles de la psychologie, les artefacts de extraction et les contenus
clairement étrangers. Il reste **conservateur** : un terme inconnu ou ambigu
n'est jamais supprimé automatiquement. L'utilisateur conserve la possibilité
de relire, modifier ou conserver chaque entrée.

Ce mécanisme n'est pas une IA autonome. C'est un moteur de règles documenté,
un lexique local et un profil adaptatif alimenté par les données que
l'utilisateur valide.

## 1. Lexique psychologique de départ

`psychologie.py` contient :

- des notions de cognition, développement, neurosciences, clinique,
  psychologie sociale et méthodologie ;
- des auteurs et courants reconnus par `analyser_cours.py` ;
- des marqueurs de vocabulaire psychologique ;
- des domaines clairement étrangers (cuisine, sport, naturalisme, etc.) et
  des artefacts de extraction (URL, légendes, titres techniques, lignes
  tronquées).

Le lexique sert à **reconnaître et prioriser**, pas à réécrire les definitions
du cours. Une définition exacte du lexique peut être consultée avec
`definition_connue`, mais l'enrichissement des fiches reste passé par
l'Encyclo puis Wikipédia.

### Injection dans l'Encyclo

`base_psychologie.py` réutilise directement `LEXIQUE_TERMS`, sans dupliquer
les définitions. Le bouton **Base psychologie** de l'Encyclo appelle
`injecter_dans_memoire()` : seules les notions absentes sont ajoutées au
glossaire, avec leur UE et leur source. Une entrée existante, notamment une
correction humaine, n'est jamais remplacée. L'injection est volontaire et ne
se fait pas automatiquement au démarrage.

Le profil adaptatif de `apprentissage.py` lit à la fois ce lexique et le
glossaire injecté. L'extracteur des fiches utilise donc la même base que
l'Encyclo, tout en continuant à privilégier les validations humaines.

## 2. Catégories de décision

`psychologie.classer_entree` retourne une décision et sa raison :

| Catégorie | Sens | Comportement de l'extracteur |
|---|---|---|
| `important` | notion reconnue par le lexique, l'Encyclo ou le vocabulaire | conservée et priorisée |
| `a_verifier` | terme inconnu ou ambigu | **conservé**, pour ne pas perdre une notion du cours |
| `hors_sujet` | domaine clairement étranger ou exclusion apprise | écarté de la proposition, avec traçabilité |
| `artifact` | URL, légende, titre technique, ligne coupée | écarté |

Les scores ne sont pas une vérité absolue. Une entrée explicitement conservée
par l'utilisateur (`validation="utilisateur"`) prime sur un indice hors sujet.
Une entrée brute présente dans l'Encyclo ne constitue pas une validation.

## 3. Apprentissage depuis l'Encyclo

`apprentissage.py` fusionne à chaque extraction :

1. le lexique de départ ;
2. les termes, auteurs, UE et occurrences de `memoire_fiches.json` ;
3. les décisions locales enregistrées dans
   `%LOCALAPPDATA%\Fiches-Revision\apprentissage.json`.

Les actions suivantes alimentent le profil :

- **Garder** une proposition de nettoyage : le terme est validé par
  l'utilisateur ;
- **Supprimer** une proposition : le terme est exclu des prochaines
  suggestions ;
- **Modifier/renommer** une entrée de l'Encyclo : l'ancien libellé est
  neutralisé et le nouveau est appris ;
- **Réattribuer une UE** dans la vue UE : le classement par UE est mémorisé.

Le fichier d'apprentissage est écrit atomiquement (fichier temporaire puis
remplacement) et limité à 200 événements d'historique. Il ne contient pas les
textes intégraux des cours. Les suppressions manuelles groupées ne sont pas
assimilées automatiquement à un jugement « hors psychologie ».

## 4. Portail:Psychologie de Wikipédia

`wikipedia_portail.py` utilise l'API MediaWiki française pour :

1. lire les liens de `Portail:Psychologie` ;
2. récupérer les introductions des articles ;
3. filtrer les articles sans lien avec la psychologie ;
4. proposer les meilleurs résultats pour un terme.

Le cache est stocké dans
`%LOCALAPPDATA%\Fiches-Revision\cache_portail_psy.json` et expire après 24 h.
En cas de panne réseau, un cache existant est utilisé ; sans cache, l'erreur
réseau est signalée.

Le portail est activé par le lanceur avec :

```text
FICHES_PORTAIL=1
```

Sans cette variable, les appels historiques restent inchangés. Dans
l'application, l'article Wikipédia exact est toujours priorisé ; le portail
est un repli lorsqu'il est introuvable ou hors sujet. La recherche de
l'Encyclo utilise aussi le portail en priorité lorsque l'option est active.

## 5. Intégration dans le pipeline

```text
Document → extraction du texte → analyser_cours
         → profil lexique + Encyclo + corrections
         → filtrage conservateur / priorisation
         → sections de fiche → completion_wikipedia / scanner_wikipedia
         → Encyclo enrichi → prochain profil plus précis
```

- `analyser_cours.py` filtre et priorise les résultats génériques.
- `fiche_flet/extraction.py` applique les mêmes règles aux sections de la
  nomenclature et ajoute le nombre et les noms des exclusions au journal.
- `nettoyage.py` utilise les mêmes règles pour les propositions de nettoyage.
- `completion_wikipedia.py` retrouve les entrées de l'Encyclo avec
  normalisation des accents et des renommages.
- `wikipedia_suggestions.py` et `recherche.py` gèrent le repli du portail.

## 6. Progression des QCM

`progression.py` conserve séparément le suivi dans
`%LOCALAPPDATA%\Fiches-Revision\progression.json`, avec une écriture atomique.
Deux bonnes réponses consécutives marquent une notion `acquis` ; une erreur la
replace `a_revoir` jusqu'à sa réacquisition. Les autres états sont `en_cours`
et `non_vu`.

Le QCM utilise `ordre_priorite()` pour présenter d'abord les termes à revoir,
puis les non vus, les termes en cours et enfin les acquis. Les réponses d'une
session sont enregistrées en une seule écriture, à la fin du bilan ou à la
fermeture si des réponses ont déjà été données. Les résumés par UE alimentent
le tableau **Notions acquises** de l'Encyclo.

## 7. Vérification et limites

Les tests headless sont isolés dans `LOCALAPPDATA` et ne dépendent pas du
réseau :

```bash
python tests/run_tests.py
python tests/test_intelligence_psychologie.py
python tests/test_portail_psychologie.py
```

Limites à garder en tête :

- un lexique ne peut pas couvrir toutes les UE et tous les termes d'un cours ;
- Wikipédia peut contenir une définition incomplète ou une homonymie ;
- une exclusion automatique de proposition n'est pas une suppression de données :
  elle demande toujours une confirmation ;
- les corrections de l'utilisateur sont la source la plus fiable d'apprentissage.

Pour enrichir le lexique, ajouter une entrée à `LEXIQUE_TERMS` dans
`psychologie.py` avec son terme, son UE et une définition courte, puis ajouter
un test dans `tests/test_intelligence_psychologie.py`.
