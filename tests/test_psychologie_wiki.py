# -*- coding: utf-8 -*-
"""Test headless : sources Wikipédia orientées psychologie."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-wiki-psycho-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wikipedia_suggestions as ws


def faux_get_json(url):
    if "w/api.php" in url:
        return {"query": {"search": [
            {"title": "Psychologie cognitive",
             "snippet": "Branche de la <b>psychologie</b>"},
            {"title": "Cuisine", "snippet": "Recette de cuisine italienne"},
        ]}}
    if "Synapse" in url:
        return {"title": "Synapse",
                "extract": "Zone de contact entre deux neurones."}
    return {"title": "Cuisine", "extract": "Recette de cuisine italienne."}


ws._get_json = faux_get_json
assert ws.est_lien_psychologie("Psychologie cognitive")
assert ws.est_lien_psychologie("Synapse", "contact entre deux neurones")
assert not ws.est_lien_psychologie("Cuisine", "Recette italienne")
print("OK détection des liens avec la psychologie")

# L'article exact hors sujet est refusé, pas injecté dans la fiche.
try:
    ws.resume("Cuisine")
except ValueError as ex:
    assert "hors sujet psychologie" in str(ex)
else:
    raise AssertionError("un article de cuisine a été accepté")
print("OK rejet d’un article exact hors sujet")

# La recherche enrichit la requête et ne retourne que les sources pertinentes.
suggestions = ws.rechercher_articles("Cuisine")
assert suggestions == [("Psychologie cognitive", "Branche de la psychologie")], \
    suggestions
print("OK suggestions filtrées sur la psychologie")

# Un terme neuroscientifique reste accepté.
titre, extrait = ws.resume("Synapse")
assert titre == "Synapse" and "neurones" in extrait
print("OK termes liés aux neurosciences acceptés")
print("TOUS LES TESTS WIKIPÉDIA PSYCHOLOGIE SONT PASSÉS")
