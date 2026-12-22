# -*- coding: utf-8 -*-
"""Tests headless du Portail:Psychologie et de son repli Wikipédia."""
import os
import sys
import tempfile
import urllib.error

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-portail-")
os.environ.pop("FICHES_PORTAIL", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wikipedia_portail as wp
import wikipedia_suggestions as ws


appels = []


def faux_get_json(url):
    appels.append(url)
    if "prop=links" in url:
        return {"query": {"pages": [{"links": [
            {"title": "Synapse"}, {"title": "Cuisine"},
            {"title": "Psychologie cognitive"},
        ]}]}}
    if "prop=extracts" in url:
        return {"query": {"pages": [
            {"title": "Synapse", "extract": "Zone de contact entre deux neurones."},
            {"title": "Cuisine", "extract": "Recette de cuisine italienne."},
            {"title": "Psychologie cognitive",
             "extract": "Branche de la psychologie qui étudie les processus cognitifs."},
        ]}}
    raise AssertionError(url)


wp._get_json = faux_get_json
articles = wp.articles_du_portail()
assert [a["titre"] for a in articles] == ["Synapse", "Psychologie cognitive"]
assert wp.rechercher_dans_portail("synapse")[0]["titre"] == "Synapse"
titre, extrait = wp.resume_depuis_portail("Synapse")
assert titre == "Synapse" and "neurones" in extrait
nombre_appels = len(appels)
wp.articles_du_portail()       # le cache évite une nouvelle requête
assert len(appels) == nombre_appels
print("OK liens du portail, filtrage, recherche, résumé et cache")

# En cas de panne réseau, le cache reste utilisable.
def panne(_url):
    raise urllib.error.URLError("hors ligne")


wp._get_json = panne
assert wp.articles_du_portail(forcer=True)
print("OK repli sur le cache hors ligne")

# Le repli du résumé est activé uniquement avec FICHES_PORTAIL=1.
os.environ["FICHES_PORTAIL"] = "1"
ws._get_json = lambda _url: {"title": "Cuisine", "extract": "Recette italienne."}
wp.resume_depuis_portail = lambda _terme: (
    "Synapse", "Zone de contact entre deux neurones.")
assert ws.resume("Cuisine") == (
    "Synapse", "Zone de contact entre deux neurones.")
print("OK repli du résumé vers le Portail quand il est activé")

# Et les suggestions utilisent le portail si la recherche classique est vide.
ws._get_json = lambda _url: {"query": {"search": []}}
wp.rechercher_dans_portail = lambda _terme, limite=5: [{
    "titre": "Synapse", "texte": "Zone de contact entre deux neurones.",
    "url": "https://fr.wikipedia.org/wiki/Synapse",
}]
assert ws.rechercher_articles("TermeInconnu") == [
    ("Synapse", "Zone de contact entre deux neurones.")]
print("OK repli des suggestions vers le Portail")
print("TOUS LES TESTS DU PORTAIL PSYCHOLOGIE SONT PASSÉS")
