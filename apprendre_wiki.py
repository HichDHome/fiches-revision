# -*- coding: utf-8 -*-
"""Apprend un article Wikipédia dans le glossaire de Fiches-Revision.

Usage :
    python apprendre_wiki.py "Sigmund Freud"
    (appelé par le skin Rainmeter : bouton « + Glossaire » de chaque résultat)

Chaîne :
    1. Récupère le résumé FR de l'article (API REST Wikipédia).
    2. Détecte l'UE : le texte de l'article est scoré avec les termes et
       auteurs déjà connus de chaque UE de la mémoire (comparaison sans
       accents). Aucun indice -> « Général ». Plus la mémoire grossit,
       plus la détection est précise.
    3. Injecte via memoire.injecter_ressource (dédoublonnage + refresh skin).
"""

import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memoire


def _sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))


def resume_wikipedia(titre):
    """Retourne (titre_canonique, extrait) ou lève une exception."""
    slug = urllib.parse.quote(titre.strip().replace(" ", "_"))
    url = ("https://fr.wikipedia.org/api/rest_v1/page/summary/" + slug
           + "?redirect=true")
    req = urllib.request.Request(url, headers={
        "User-Agent": "Fiches-RevisionPanel/1.0 (glossaire local, usage personnel)"})
    with urllib.request.urlopen(req, timeout=10) as r:
        d = json.load(r)
    return (d.get("title") or titre,
            (d.get("extract") or "").strip())


def detecter_ue(texte, m):
    """Score chaque UE connue avec les termes/auteurs déjà appris."""
    texte_n = _sans_accents(texte.lower())
    scores = {}
    entrees = list(m.get("glossaire", {}).values()) \
        + list(m.get("auteurs", {}).values())
    for e in entrees:
        ue = (e.get("ue") or "Général").strip() or "Général"
        sac = scores.setdefault(ue, set())
        for champ in ("terme", "nom"):
            v = (e.get(champ) or "").strip()
            if len(v) >= 4:
                sac.add(_sans_accents(v.lower()))
        # mots du nom d'UE (ignorer 'UE', 'de', ...)
        for mot in re.findall(r"[a-zA-ZÀ-ÿ]{5,}", ue):
            sac.add(_sans_accents(mot.lower()))
    meilleur, score_max = "Général", 0
    for ue, mots in scores.items():
        if ue == "Général":
            continue
        s = sum(len(re.findall(r"\b" + re.escape(mot) + r"(?:s|x)?\b",
                               texte_n))
                for mot in mots)
        if s > score_max:
            meilleur, score_max = ue, s
    return meilleur, score_max


def tronquer(texte, limite=400):
    if len(texte) <= limite:
        return texte
    coupe = texte[:limite]
    point = max(coupe.rfind(". "), coupe.rfind("» "))
    if point > 120:
        return coupe[:point + 1]
    return coupe.rstrip() + "…"


def main():
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        print("usage : apprendre_wiki.py \"Titre article\"")
        return 1
    brut = sys.argv[1].strip()
    if brut.lower().startswith("rechercher"):
        print("rien à apprendre (placeholder)")
        return 0

    m = memoire.charger()
    if brut.lower() in {t.lower() for t in m.get("auteurs", {})}:
        type_r = "auteur"
    else:
        type_r = "definition"

    try:
        titre, extrait = resume_wikipedia(brut)
    except Exception as exc:
        print(f"Wikipédia injoignable pour « {brut} » : {exc}")
        return 2
    if not extrait:
        print(f"pas de résumé Wikipédia pour « {brut} »")
        return 0

    ue, score = detecter_ue(titre + "\n" + extrait, m)
    definition = tronquer(extrait)
    retour, message = memoire.injecter_ressource(
        ue, type_r, titre, definition)
    print(f"{message} | UE={ue} (indices : {score}) "
          f"| source : Wikipédia")
    return 0


if __name__ == "__main__":
    sys.exit(main())
