# -*- coding: utf-8 -*-
"""Cache persistant des résultats de recherche et des résumés Wikipédia.

Tous les résultats obtenus auprès des sources ouvertes (Wikipedia, Wikidata,
OpenAlex, PubMed, HAL…) et les résumés d'articles sont conservés **à
l'illimité** dans ``%LOCALAPPDATA%\\Fiches-Revision\\cache_recherche.json`` :

- la recherche multi-sources (`recherche.chercher`) ne refait pas d'appels
  réseau pour une requête déjà connue ;
- la complétion de fiches (`wikipedia_suggestions.resume` /
  `rechercher_articles`) réutilise les résumés déjà récupérés ;
- l'Encyclo propose ces résultats avec validation (bouton « + Encyclo »),
  sans injection automatique dans le glossaire.

Le cache ne s'expire pas tout seul : il n'est invalidé que sur demande
explicite (`invalider` / ``recherche.py --rafraichir``) ou quand l'utilisateur
vide le cache. Les écritures sont sérialisées par un verrou pour supporter
plusieurs threads (recherches en arrière-plan, complétion…).
"""

import json
import os
import threading
import unicodedata
from datetime import date

_VERROU = threading.Lock()


def _chemin():
    import memoire
    return os.path.join(memoire.DOSSIER_DONNEES, "cache_recherche.json")


def _normaliser(texte):
    """Minuscules, sans accents, espaces collapsés — pour des clés stables."""
    t = unicodedata.normalize("NFKD", (texte or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.split())


def _vide():
    return {"version": 1, "recherches": {}, "resumes": {}, "articles": {}}


def _charger():
    try:
        with open(_chemin(), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return _vide()
        for cle in ("recherches", "resumes", "articles"):
            data.setdefault(cle, {})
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


def _cle_recherche(requete, noms):
    sources = "|".join(sorted(noms)) if noms else "*"
    return f"{_normaliser(requete)} || {sources}"


# ----------------------------------------------------------------------------
# Résultats de recherche multi-sources
# ----------------------------------------------------------------------------
def get_recherche(requete, noms=None):
    """Retourne ``{source: [items]}`` en cache, ou None si absent."""
    with _VERROU:
        entree = _charger()["recherches"].get(_cle_recherche(requete, noms))
        return entree.get("resultats") if entree else None


def set_recherche(requete, noms, resultats):
    """Mémore ``{source: [items]}`` pour une requête (illimité)."""
    with _VERROU:
        data = _charger()
        data["recherches"][_cle_recherche(requete, noms)] = {
            "requete": requete,
            "sources": sorted(noms) if noms else "*",
            "date": date.today().isoformat(),
            "resultats": resultats,
        }
        _sauvegarder(data)


# ----------------------------------------------------------------------------
# Résumés d'articles (complétion de fiches)
# ----------------------------------------------------------------------------
def get_resume(titre):
    """Retourne ``(titre_canonique, extrait)`` en cache, ou None."""
    with _VERROU:
        entree = _charger()["resumes"].get(_normaliser(titre))
        if not entree:
            return None
        return tuple(entree.get("valeur") or ()) or None


def set_resume(titre, valeur):
    """Mémore ``(titre_canonique, extrait)`` pour un titre d'article."""
    if not valeur:
        return
    with _VERROU:
        data = _charger()
        data["resumes"][_normaliser(titre)] = {
            "titre": titre,
            "date": date.today().isoformat(),
            "valeur": list(valeur),
        }
        _sauvegarder(data)


# ----------------------------------------------------------------------------
# Suggestions d'articles (recherche plein texte orientée)
# ----------------------------------------------------------------------------
def get_articles(terme, limite=5):
    """Retourne ``[(titre, extrait), ...]`` en cache, ou None si absent."""
    with _VERROU:
        entree = _charger()["articles"].get(
            f"{_normaliser(terme)} || {limite}")
        return entree.get("valeur") if entree else None


def set_articles(terme, limite, suggestions):
    """Mémore les suggestions ``[(titre, extrait), ...]``."""
    with _VERROU:
        data = _charger()
        data["articles"][f"{_normaliser(terme)} || {limite}"] = {
            "terme": terme,
            "date": date.today().isoformat(),
            "valeur": [list(s) for s in suggestions],
        }
        _sauvegarder(data)


# ----------------------------------------------------------------------------
# Invalidations / statistiques
# ----------------------------------------------------------------------------
def invalider(requete=None, noms=None):
    """Invalide une entrée de recherche, ou tout le cache si `requete` est None.

    Les résumés et suggestions ne sont pas touchés sauf `requete=None`
    (qui vide complètement le cache).
    """
    with _VERROU:
        data = _charger()
        if requete is None:
            data = _vide()
        else:
            data["recherches"].pop(_cle_recherche(requete, noms), None)
        _sauvegarder(data)


def vider():
    """Vide complètement le cache (recherches, résumés, suggestions)."""
    with _VERROU:
        _sauvegarder(_vide())


def stats():
    """Retourne un dict de comptages pour l'affichage / les tests."""
    with _VERROU:
        data = _charger()
        return {cle: len(data[cle]) for cle in ("recherches", "resumes",
                                                "articles")}
