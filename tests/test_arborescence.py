# -*- coding: utf-8 -*-
"""Test headless : arborescence du Portail:Psychologie et prédiction.

L'API Wikipedia est simulée (aucun réseau) pour vérifier la construction de
l'index depuis l'arborescence des catégories, la récupération des
catégories d'articles, la prédiction disciplinaire et le tri psychologie
d'abord.
"""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-arbo-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psychologie_arborescence as pa

# --- API simulée ----------------------------------------------------------
# Arborescence des catégories (sous-catégories par catégorie parente).
ARBO = {
    "Catégorie:Branche de la psychologie": [
        "Catégorie:Psychologie cognitive",
        "Catégorie:Psychologie clinique",
        "Catégorie:Page utilisant P1296",       # méta : doit être filtrée
    ],
    "Catégorie:Thème étudié en psychologie": [
        "Catégorie:Intelligence",
    ],
}
# Catégories des articles à prédire.
CATEGORIES = {
    "Permanence de l'objet": ["Catégorie:Psychologie cognitive"],
    "Intelligence": ["Catégorie:Intelligence"],
    "Mémoire": ["Catégorie:Cuisine française"],     # catégorie hors index
    "Recette de cuisine au chocolat": ["Catégorie:Cuisine française"],
    "Page de maintenance": ["Catégorie:Page utilisant P1296"],  # méta
}


def faux_get_json(params):
    if params.get("list") == "categorymembers":
        return {"query": {"categorymembers": [
            {"title": t} for t in ARBO.get(params["cmtitle"], [])]}}
    if params.get("prop") == "categories":
        titres = params["titles"].split("|")
        pages = [{"title": t,
                  "categories": [{"title": c} for c in CATEGORIES.get(t, [])]}
                 for t in titres]
        return {"query": {"pages": pages}}
    raise AssertionError(f"requête inattendue : {params}")


pa._get_json = faux_get_json
pa.PAUSE = 0          # pas de pause en test

# --- 1. construction de l'index depuis l'arborescence formelle ------------
index = pa.construire_arborescence(forcer=True)
cle_cog = pa._cle_categorie("Catégorie:Psychologie cognitive")
cle_int = pa._cle_categorie("Catégorie:Intelligence")
cle_meta = pa._cle_categorie("Catégorie:Page utilisant P1296")
assert cle_cog in index, index
assert cle_int in index, index
assert index[cle_cog] == "Psychologie cognitive"
assert index[cle_int] == "Intelligence"
# niveau 1 : les racines disciplinaires sont des branches valides
assert pa._cle_categorie("Catégorie:Branche de la psychologie") in index
# catégories méta filtrées, même si renvoyées par l'API
assert cle_meta not in index, index
assert pa._est_categorie_meta("Catégorie:Page utilisant P1296") is True
assert pa._est_categorie_meta("Catégorie:Psychologie cognitive") is False
print("OK index construit depuis l'arborescence (catégories méta filtrées)")

# --- 2. catégories des articles (groupées + cache) ------------------------
cats = pa.categories_articles(["Permanence de l'objet", "Intelligence"])
assert cats["Permanence de l'objet"] == ["Catégorie:Psychologie cognitive"]
assert cats["Intelligence"] == ["Catégorie:Intelligence"]
print("OK catégories des articles")

# --- 3. prédiction disciplinaire ------------------------------------------
items = [
    {"titre": "Recette de cuisine au chocolat", "texte": "Ingrédients…"},
    {"titre": "Intelligence", "texte": "Capacité mentale…"},
    {"titre": "Permanence de l'objet", "texte": "Notion du développement…"},
    # catégorie hors index mais texte clairement psychologie -> repli
    {"titre": "Mémoire", "texte": "Neurotransmetteur de la récompense et mémoire"},
    # seule catégorie méta -> ne doit PAS être prédite psy via l'index
    {"titre": "Page de maintenance", "texte": "Contenu neutre sans indice"},
]
resultats = pa.predire(items)

par_titre = {it["titre"]: it for it in resultats}
assert par_titre["Permanence de l'objet"]["psychologie"] is True
assert par_titre["Permanence de l'objet"]["branche"] == "Psychologie cognitive"
assert par_titre["Permanence de l'objet"]["score_psy"] == 2
assert par_titre["Intelligence"]["psychologie"] is True
assert par_titre["Intelligence"]["branche"] == "Intelligence"
assert par_titre["Recette de cuisine au chocolat"]["psychologie"] is False
assert par_titre["Recette de cuisine au chocolat"]["branche"] == "Hors domaine"
# repli mots-clés : catégories hors index mais texte psychologie
assert par_titre["Mémoire"]["psychologie"] is True
assert par_titre["Mémoire"]["score_psy"] == 1
# catégorie méta ignorée : pas de faux positif via l'index
assert par_titre["Page de maintenance"]["psychologie"] is False
assert par_titre["Page de maintenance"]["branche"] == "Hors domaine"
print("OK prédiction : branche arborescence + repli mots-clés + hors domaine")

# --- 4. tri : psychologie d'abord, hors domaine à la fin -------------------
scores = [it["score_psy"] for it in resultats]
assert scores == sorted(scores, reverse=True), scores
hors = [it["titre"] for it in resultats if it["score_psy"] == 0]
assert "Recette de cuisine au chocolat" in hors
assert "Page de maintenance" in hors
print("OK tri psychologie d'abord, hors domaine en fin")

print("TOUS LES TESTS ARBORESCENCE SONT PASSÉS")
