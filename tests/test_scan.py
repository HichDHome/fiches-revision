# -*- coding: utf-8 -*-
"""Test du scanner Wikipédia avec LOCALAPPDATA isolé et Wikipédia simulé."""
import os
import sys
import tempfile
import urllib.error

sys.stdout.reconfigure(errors="replace")
tmp = tempfile.mkdtemp(prefix="fiches-test-")
os.environ["LOCALAPPDATA"] = tmp
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import memoire
import scanner_wikipedia as sc
import wikipedia_suggestions as ws

DATA = {
    "titre": "Cours de neurochimie", "sous_titre": "Communication cellulaire",
    "ue": "Neurosciences Fondamentales", "meta": {},
    "recto": [
        {"type": "table", "titre": "Définitions",
         "colonnes": ["Terme", "Définition"],
         "lignes": [
             ["Neurone", "Cellule excitable du système nerveux assurant la conduction de l'influx nerveux."],
             ["Synapse", "Zone de communication entre deux neurones via des neurotransmetteurs."],
             ["INTRODUCTION", "Prérequis indispensables pour ce cours"],
             ["Adapté de", "http://raymond.rodriguez1.free.fr/image.jpg"],
         ]},
    ],
    "verso": [
        {"type": "liste", "titre": "Notions",
         "items": [{"terme": "Neurotransmetteur", "detail": ""}]},
        {"type": "table", "titre": "Auteurs", "colonnes": ["Auteur", "Contribution"],
         "lignes": [["Odile Viltart", "Cours de neurochimie fondamental"]]},
    ],
}


def fake_resume(titre):
    if titre.lower().startswith("neurone"):
        return ("Neurone", "Le neurone est une cellule du tissu nerveux. "
                            "Il conduit l'influx nerveux.")
    raise RuntimeError("introuvable")


ws.resume = fake_resume
stats = sc.scanner_fiches([("cours1.json", DATA)])
print("STATS1", sc.message_stats(stats))
m = memoire.charger()
assert "neurone" in m["glossaire"], "Neurone absent"
assert m["glossaire"]["neurone"]["source"] == "wikipedia"
assert m["glossaire"]["neurone"]["ue"] == "Neurosciences Fondamentales"
assert "synapse" in m["glossaire"], "Synapse devrait venir de la fiche"
assert m["glossaire"]["synapse"]["source"] == "fiche"
assert "introduction" not in m["glossaire"], "faux terme INTRODUCTION créé"
assert not any("http" in k for k in m["glossaire"])
assert "neurotransmetteur" not in m["glossaire"], "terme sans explication créé"
assert "odile viltart" in m["auteurs"], "auteur absent"
print("OK test 1 (wiki simulé)")


def fake_resume2(titre):
    if titre.lower().startswith("synapse"):
        return ("Synapse", "La synapse est une zone de contact entre deux "
                            "neurones où circulent les neurotransmetteurs.")
    return fake_resume(titre)


ws.resume = fake_resume2
m["glossaire"]["synapse"]["definition"] = "Définition manuelle déjà bonne et longue suffisamment."
memoire.sauvegarder(m)
stats = sc.scanner_fiches([("cours1.json", DATA)])
print("STATS2", sc.message_stats(stats))
m = memoire.charger()
assert m["glossaire"]["synapse"]["definition"].startswith("Définition manuelle")
assert any("zone de contact" in v for v in m["glossaire"]["synapse"].get("variantes", [])), \
    "variante Wikipédia absente"
assert stats["enrichis"] >= 1
print("OK test 2 (existant préservé + variante wiki)")


def fake_reseau(titre):
    raise urllib.error.URLError("hors ligne")


ws.resume = fake_reseau
stats = sc.scanner_fiches([("cours1.json", DATA)])
assert stats["reseau"] >= 1, stats
assert "injoignable" in sc.message_stats(stats)
print("OK erreur réseau distinguée des articles introuvables")
print("TOUS LES TESTS SONT PASSÉS")
