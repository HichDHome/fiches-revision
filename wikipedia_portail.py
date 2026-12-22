# -*- coding: utf-8 -*-
"""Accès au Portail:Psychologie de Wikipédia en français.

Le module récupère les liens du portail (puis leurs introductions), les filtre
avec les règles de pertinence psychologie et met le résultat en cache local.
Aucune donnée de cours n'est envoyée : seules les requetes de termes sont
utilisées pour choisir un article.
"""
import difflib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://fr.wikipedia.org/w/api.php"
REST = "https://fr.wikipedia.org/api/rest_v1/page/summary/"
PORTAL_TITRE = "Portail:Psychologie"
CACHE_TTL = 24 * 3600
UA = {"User-Agent": "Fiches-Revision/1.0 (Portail psychologie, usage personnel)"}


def _cache_chemin():
    import memoire
    return os.path.join(memoire.DOSSIER_DONNEES, "cache_portail_psy.json")


def _get_json(url):
    """GET JSON avec trois essais et une pause en cas de limitation."""
    for essai in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=15) as reponse:
                return json.load(reponse)
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and essai < 2:
                time.sleep(2 ** (essai + 1))
                continue
            raise


def _pages(data):
    pages = (data.get("query") or {}).get("pages") or []
    if isinstance(pages, dict):
        return list(pages.values())
    return pages


def _liens_portail():
    params = urllib.parse.urlencode({
        "action": "query", "prop": "links", "titles": PORTAL_TITRE,
        "pllimit": "max", "format": "json", "formatversion": "2",
    })
    data = _get_json(API + "?" + params)
    titres = []
    for page in _pages(data):
        for lien in page.get("links") or []:
            titre = (lien.get("title") or "").strip()
            if not titre or titre.startswith(("Portail:", "Fichier:", "Image:",
                                               "Catégorie:", "Aide:", "Spécial:")):
                continue
            if titre not in titres:
                titres.append(titre)
    if titres:
        return titres

    # Repli si le portail change de structure : catégorie racine.
    params = urllib.parse.urlencode({
        "action": "query", "list": "categorymembers",
        "cmtitle": "Catégorie:Psychologie", "cmtype": "page",
        "cmlimit": "200", "format": "json", "formatversion": "2",
    })
    data = _get_json(API + "?" + params)
    return [m.get("title", "") for m in data.get("query", {}).get("categorymembers", [])
            if m.get("title")]


def _extraits(titres):
    articles = []
    for debut in range(0, len(titres), 20):
        lot = titres[debut:debut + 20]
        params = urllib.parse.urlencode({
            "action": "query", "prop": "extracts", "explaintext": "1",
            "exintro": "1", "redirects": "1", "titles": "|".join(lot),
            "format": "json", "formatversion": "2",
        })
        data = _get_json(API + "?" + params)
        for page in _pages(data):
            titre = (page.get("title") or "").strip()
            if not titre:
                continue
            articles.append({
                "titre": titre,
                "texte": (page.get("extract") or "").strip(),
                "url": "https://fr.wikipedia.org/wiki/"
                       + urllib.parse.quote(titre.replace(" ", "_")),
            })
    return articles


def _cache_valide(data):
    try:
        return isinstance(data, dict) and bool(data.get("articles")) and \
            time.time() - float(data.get("date", 0)) < CACHE_TTL
    except (TypeError, ValueError):
        return False


def _lire_cache():
    try:
        with open(_cache_chemin(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError, ValueError, TypeError):
        return None


def _ecrire_cache(articles):
    chemin = _cache_chemin()
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    temporaire = chemin + ".tmp"
    with open(temporaire, "w", encoding="utf-8") as f:
        json.dump({"date": time.time(), "articles": articles},
                  f, ensure_ascii=False, indent=2)
    os.replace(temporaire, chemin)


def articles_du_portail(limite=100, forcer=False):
    """Retourne les articles du portail, avec cache de 24 heures.

    En cas d'indisponibilité réseau, un cache même ancien est utilisé. Sans
    cache, l'erreur réseau est remontée à l'appelant pour un message explicite.
    """
    cache = _lire_cache()
    if not forcer and _cache_valide(cache):
        return cache["articles"][:limite]
    try:
        titres = _liens_portail()
        articles = _extraits(titres)
        from wikipedia_suggestions import est_lien_psychologie
        articles = [a for a in articles
                    if est_lien_psychologie(a["titre"], a["texte"])]
        try:
            _ecrire_cache(articles)
        except OSError:
            pass       # le résultat reste utilisable si le cache est inaccessible
        return articles[:limite]
    except Exception:
        if cache and cache.get("articles"):
            return cache["articles"][:limite]
        raise


def _score(terme, article):
    from psychologie import normaliser
    requete = normaliser(terme)
    titre = normaliser(article.get("titre"))
    texte = normaliser(article.get("texte"))
    if not requete:
        return 0
    if titre == requete:
        return 100
    if requete in titre:
        return 75
    mots = requete.split()
    if mots and all(mot in titre or mot in texte for mot in mots):
        return 50
    ratio = difflib.SequenceMatcher(None, requete, titre).ratio()
    return int(60 * ratio) if ratio >= 0.55 else 0


def rechercher_dans_portail(terme, limite=5):
    """Cherche un terme dans les articles du portail, sans appel Wikipedia brut."""
    articles = articles_du_portail()
    resultats = []
    for article in articles:
        score = _score(terme, article)
        if score >= 35:
            resultats.append({**article, "score": score})
    resultats.sort(key=lambda a: (-a["score"], a["titre"].lower()))
    return resultats[:limite]


def resume_depuis_portail(terme):
    """Retourne ``(titre, introduction)`` pour le meilleur article du portail."""
    candidats = rechercher_dans_portail(terme, limite=1)
    if not candidats or candidats[0]["score"] < 40:
        raise ValueError("article hors sujet psychologie")
    meilleur = candidats[0]
    if meilleur.get("texte"):
        return meilleur["titre"], meilleur["texte"]

    # Certains liens n'ont pas d'extrait dans le lot : récupération du résumé.
    slug = urllib.parse.quote(meilleur["titre"].strip().replace(" ", "_"))
    data = _get_json(REST + slug + "?redirect=true")
    titre = data.get("title") or meilleur["titre"]
    extrait = (data.get("extract") or "").strip()
    from wikipedia_suggestions import est_lien_psychologie
    if not est_lien_psychologie(titre, extrait):
        raise ValueError("article hors sujet psychologie")
    return titre, extrait
