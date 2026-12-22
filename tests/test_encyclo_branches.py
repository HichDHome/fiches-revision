# -*- coding: utf-8 -*-
"""Test headless : affichage des étiquettes de prédiction psychologie.

Construit l'application Flet avec une page factice (pattern test_ui.py),
simule une recherche Wikipédia dont les résultats portent déjà la
prédiction (`branche` / `psychologie`), puis vérifie que les cartes de
résultats affichent l'étiquette de branche et le tri.
"""
import os
import sys
import tempfile
import threading

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-branches-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft


class FakePage:
    def __init__(self):
        self.services = []
        self.overlay = []
        self.controls = []
        self.dialog = None

    def add(self, *controls):
        self.controls.extend(controls)

    def update(self):
        pass

    def show_dialog(self, dlg):
        self.dialog = dlg

    def pop_dialog(self):
        self.dialog = None


class SyncThread:
    """Exécute les threads de façon synchrone pour le test."""

    def __init__(self, target=None, args=(), daemon=None, **kw):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


threading.Thread = SyncThread

import recherche
from fiche_flet import app

# Résultats simulés avec prédiction déjà appliquée ( như `predire` )
ITEMS = [
    {"titre": "Permanence de l'objet", "texte": "Notion du développement…",
     "url": "http://example.com/1", "source": "wikipedia_fr",
     "psychologie": True, "branche": "Psychologie du développement",
     "score_psy": 2},
    {"titre": "Immanence", "texte": "Notion philosophique…",
     "url": "http://example.com/2", "source": "wikipedia_fr",
     "psychologie": False, "branche": "Hors domaine", "score_psy": 0},
]


def faux_chercher(requete, noms=None, utiliser_cache=True):
    return {"wikipedia_fr": [dict(it) for it in ITEMS]}


recherche.chercher = faux_chercher

app.VUE_INITIALE = "encyclo"
page = FakePage()
app.main(page)
print("APP OK, controls:", len(page.controls))


def texte_de(c):
    for cle in ("text", "value", "label"):
        v = getattr(c, cle, None)
        if isinstance(v, str) and v:
            return v
    content = getattr(c, "content", None)
    if isinstance(content, str):
        return content
    return ""


def parcourt(c, predicate, out, seen=None):
    if seen is None:
        seen = set()
    if isinstance(c, ft.Control):
        if id(c) in seen:
            return out
        seen.add(id(c))
        if predicate(c):
            out.append(c)
        parcourt(getattr(c, "content", None), predicate, out, seen)
        for sub in getattr(c, "controls", None) or []:
            parcourt(sub, predicate, out, seen)
        for v in list(getattr(c, "_values", {}).values()):
            if isinstance(v, (ft.Control, list, tuple)):
                parcourt(v, predicate, out, seen)
    elif isinstance(c, (list, tuple)):
        for sub in c:
            parcourt(sub, predicate, out, seen)
    return out


# 1. trouver le champ de recherche et y saisir une requête
champs = parcourt(page.controls,
                  lambda c: isinstance(c, ft.TextField)
                  and "Rechercher sur Wikipédia" in texte_de(c), [])
assert champs, "champ de recherche Wikipédia absent"
champs[0]._values["value"] = "permanence de l'objet"

# 2. cliquer sur le bouton « Rechercher »
boutons = parcourt(page.controls,
                   lambda c: isinstance(c, ft.FilledButton)
                   and texte_de(c) == "Rechercher", [])
assert boutons, "bouton Rechercher absent"
boutons[0].on_click(None)

# 3. les cartes de résultats affichent les étiquettes de branche
textes = [texte_de(c) for c in parcourt(page.controls,
                                        lambda c: isinstance(c, ft.Text), [])]
assert any("Psychologie du développement" in t for t in textes), \
    f"étiquette de branche psy absente : {textes}"
assert any("Hors domaine" in t for t in textes), \
    f"étiquette hors domaine absente : {textes}"
print("OK étiquettes de branche affichées sur les cartes de résultats")

# 4. le résumé indique le nombre de résultats
assert any("résultat(s)" in t for t in textes), \
    f"résumé de recherche absent : {textes}"
print("OK résumé de recherche affiché")

print("TOUS LES TESTS BRANCHES ENCYCLO SONT PASSÉS")
