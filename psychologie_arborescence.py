# -*- coding: utf-8 -*-
"""Arborescence du Portail:Psychologie de Wikipédia et prédiction disciplinaire.

Le Portail:Psychologie s'appuie sur l'arbre des catégories de
``Catégorie:Psychologie`` (voir ``Portail:Psychologie/Arborescence`` qui
utilise ``<categorytree>Psychologie</categorytree>``). Ce module :

1. construit et met en cache local cet arbre (profondeur 2, avec pauses et
   retries anti-429) dans ``%LOCALAPPDATA%\\Fiches-Revision\\
   arborescence_psy.json`` — une fois construit, il n'est plus requis
   d'appeler l'API pour le rechargement ;
2. récupère et met en cache les **catégories des articles** (requêtes
   groupées) ;
3. **prédit** si un article relève de la psychologie en matchant ses
   catégories contre l'arborescence, avec repli sur le filtre de
   mots-clés ``wikipedia_suggestions.est_lien_psychologie``.

La prédiction retourne pour chaque article une étiquette de branche
disciplinaire (ex. « Psychologie cognitive ») ou « Hors domaine », afin
de trier les résultats de recherche : psychologie d'abord.
"""

import json
import os
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

API = "https://fr.wikipedia.org/w/api.php"
UA = {"User-Agent": "Fiches-Revision/1.0 (arborescence psychologie, usage personnel)"}
RACINE = "Catégorie:Psychologie"
# Racines disciplinaires de niveau 1 dont on descend l'arborescence (les
# plus utiles pour classifier un article) — limiter cette liste limite le
# nombre d'appels API lors de la construction de l'index.
RACINES_DISCIPLINAIRES = [
    "Branche de la psychologie",
    "Concept de psychologie",
    "Thème étudié en psychologie",
    "Théorie psychologique",
    "Cadre de travail en psychologie",
    "Champ connexe à la psychologie",
    "Histoire de la psychologie",
    "Psychologie morale",
    "Psychothérapie",
    "Méthodologie en psychologie",
    "Recherche en psychologie",
    "Expérience de psychologie",
    "Loi en psychologie",
    "Controverse en psychologie",
    "Distinction en psychologie",
    "Études de psychologie",
]
PROFONDEUR = 2              # racine + 2 niveaux de sous-catégories
PAUSE = 2.0                 # pause entre appels pour ménager l'API
MAX_CATEGORIES = 800        # garde-fou sur la taille de l'index


def _normaliser(texte):
    t = unicodedata.normalize("NFKD", (texte or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.split())


def _cle_categorie(titre):
    """Clé normalisée d'une catégorie, sans le préfixe « Catégorie: »."""
    return _normaliser((titre or "").replace("Catégorie:", ""))


def _chemin():
    import memoire
    return os.path.join(memoire.DOSSIER_DONNEES, "arborescence_psy.json")


# ----------------------------------------------------------------------------
# Appels API avec retries anti-429
# ----------------------------------------------------------------------------
def _get_json(params):
    url = API + "?" + urllib.parse.urlencode(params)
    for essai in range(4):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 and essai < 3:
                time.sleep(4 * (essai + 1))
                continue
            raise
    raise RuntimeError("Wikipédia inaccessible (429)")


def _sous_categories(cat_titre):
    """Noms des sous-catégories directes d'une catégorie."""
    d = _get_json({
        "action": "query", "list": "categorymembers", "cmtitle": cat_titre,
        "cmtype": "subcat", "cmlimit": "max", "format": "json"})
    return [m["title"] for m in d.get("query", {}).get("categorymembers", [])]


# ----------------------------------------------------------------------------
# Construction / chargement de l'arborescence (cache persistant)
# ----------------------------------------------------------------------------
def _vide():
    return {"version": 1, "date": None, "categories": {}, "articles": {}}


def _charger_fichier():
    try:
        with open(_chemin(), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return _vide()
        data.setdefault("categories", {})
        data.setdefault("articles", {})
        return data
    except (OSError, ValueError, TypeError):
        return _vide()


def _sauvegarder(data):
    chemin = _chemin()
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    temporaire = chemin + ".tmp"
    with open(temporaire, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(temporaire, chemin)


def construire_arborescence(forcer=False):
    """Retourne l'index `{categorie_normalisee: branche}` de l'arbre psy.

    L'index est construit en parcourant l'**arborescence formelle des
    catégories** de ``Catégorie:Psychologie`` (celle que le Portail utilise
    via ``<categorytree>Psychologie</categorytree>`) : on part des racines
    disciplinaires de niveau 1 et on descend leurs sous-catégories
    (profondeur 2). Par construction, l'index ne contient que des
    catégories disciplinaires — pas de bruit de maintenance Wikipédia.

    La « branche » retenue est la catégorie elle-même (ex. « Psychologie
    cognitive »), lisible comme étiquette. Le résultat est mis en cache
    localement ; les appels API ne sont refaits que si ``forcer``.
    """
    data = _charger_fichier()
    if data["categories"] and not forcer:
        return data["categories"]

    index = {}
    # Niveau 1 : les racines disciplinaires elles-mêmes sont des branches.
    for nom in RACINES_DISCIPLINAIRES:
        index[_cle_categorie("Catégorie:" + nom)] = nom
    # Niveau 2 : sous-catégories de chaque racine disciplinaire.
    for nom in RACINES_DISCIPLINAIRES:
        try:
            sous = _sous_categories("Catégorie:" + nom)
        except Exception:
            continue       # catégorie inaccessible : on garde l'existant
        for s in sous:
            if _est_categorie_meta(s):
                continue
            cle = _cle_categorie(s)
            if cle and cle not in index:
                index[cle] = s.replace("Catégorie:", "")
        time.sleep(PAUSE)
    index[_cle_categorie(RACINE)] = RACINE

    data = _charger_fichier()
    data["categories"] = index
    data["date"] = date.today().isoformat()
    try:
        _sauvegarder(data)
    except OSError:
        pass
    return index


def categories_index():
    """Index chargé (construction à la première utilisation)."""
    return construire_arborescence()


# ----------------------------------------------------------------------------
# Catégories des articles (requêtes groupées + cache)
# ----------------------------------------------------------------------------
def categories_articles(titres):
    """Retourne `{titre: [categories]}` pour une liste de titres d'articles.

    Les catégories déjà connues sont lues dans le cache ; seuls les titres
    inconnus déclenchent un appel API groupé (50 titres max par requête).
    """
    data = _charger_fichier()
    cache = data["articles"]
    manquants = [t for t in titres if _normaliser(t) not in cache]
    for debut in range(0, len(manquants), 50):
        lot = manquants[debut:debut + 50]
        try:
            d = _get_json({
                "action": "query", "prop": "categories", "titles": "|".join(lot),
                "cllimit": "max", "format": "json", "formatversion": "2"})
        except Exception:
            continue       # on garde ce qu'on a en cache
        pages = d.get("query", {}).get("pages") or []
        for p in pages:
            titre = p.get("title", "")
            cats = [c.get("title", "") for c in p.get("categories", [])]
            cache[_normaliser(titre)] = cats
        time.sleep(PAUSE)
    try:
        data["articles"] = cache
        _sauvegarder(data)
    except OSError:
        pass
    return {t: cache.get(_normaliser(t), []) for t in titres}


# ----------------------------------------------------------------------------
# Prédiction disciplinaire
# ----------------------------------------------------------------------------
HORS_DOMAINE = "Hors domaine"

# Catégories de maintenance Wikipédia (notice d'autorité, maintenance de
# page, homonymie…) : elles ne disent rien de la discipline et provoqueraient
# des faux positifs si elles matcheaient l'index. On les ignore.
_META_MARQUEURS = (
    "page utilisant", "page pointant", "page avec",
    "article contenant", "article utilisant", "article de wikipédia",
    "article de wikipedia", "article orphelin", "a recycler",
    "à recycler", "liste de", "liste en rapport",
    "wikipédia", "wikipedia", "portail", "débat", "debat",
    "modèle", "modele", "notification", "ébauche", "ebauche",
    "homonymie",
)


def _est_categorie_meta(nom_categorie):
    """True si la catégorie est une catégorie de maintenance Wikipédia."""
    cle = _normaliser(nom_categorie.replace("Catégorie:", ""))
    return any(cle.startswith(m) for m in _META_MARQUEURS)


def _branche_pour_categories(cats, index):
    """Branche disciplinaire la plus spécifique matchant l'index, ou None."""
    meilleur = None
    for c in cats:
        if _est_categorie_meta(c):
            continue
        cle = _cle_categorie(c)
        if cle in index:
            # préférer la catégorie la plus longue (plus spécifique)
            if meilleur is None or len(c) > len(meilleur):
                meilleur = c.replace("Catégorie:", "")
    return meilleur


def predire(items):
    """Enrichit des items ``{titre, texte}`` avec la prediction psychologie.

    Ajoute à chaque item :
    - ``psychologie`` : True si l'article relève de la psychologie ;
    - ``branche``     : la branche disciplinaire (ex. « Psychologie
      cognitive ») ou « Hors domaine » ;
    - ``score_psy``   : 2 = catégories arborescence, 1 = repli mots-clés,
      0 = hors domaine.

    Retourne la liste triée : psychologie d'abord (par branche), hors
    domaine à la fin. Les items sans titre sont conservés en fin de liste.
    """
    from wikipedia_suggestions import est_lien_psychologie

    index = categories_index()
    titres = [it.get("titre", "") for it in items if it.get("titre")]
    cats_par_titre = categories_articles(titres) if titres else {}

    for it in items:
        titre = it.get("titre", "")
        cats = cats_par_titre.get(titre, [])
        branche = _branche_pour_categories(cats, index)
        if branche:
            it["psychologie"] = True
            it["branche"] = branche
            it["score_psy"] = 2
        elif est_lien_psychologie(titre, it.get("texte", "")):
            it["psychologie"] = True
            it["branche"] = "Psychologie (mots-clés)"
            it["score_psy"] = 1
        else:
            it["psychologie"] = False
            it["branche"] = HORS_DOMAINE
            it["score_psy"] = 0

    items.sort(key=lambda it: (-it.get("score_psy", 0),
                               it.get("branche", ""),
                               (it.get("titre") or "").lower()))
    return items
