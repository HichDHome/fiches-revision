# -*- coding: utf-8 -*-
"""Test headless : édition inline des contenus de l’aperçu."""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-apercu-edition-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
from fiche_flet import apercu


DATA = {"recto": [
    {"type": "table", "titre": "Définitions",
     "colonnes": ["Terme", "Définition"], "lignes": [["a", "b"]]},
    {"type": "liste", "titre": "Notions",
     "items": [{"terme": "x", "detail": "y"}]},
    {"type": "texte", "titre": "Texte", "paragraphes": ["paragraphe"]},
    {"type": "attention", "titre": None, "texte": "attention initiale"}],
    "verso": []}


def walk_all(c, predicate, out, seen=None):
    if seen is None:
        seen = set()
    if isinstance(c, ft.Control):
        if id(c) in seen:
            return out
        seen.add(id(c))
        if predicate(c):
            out.append(c)
        for cle in ("content", "controls", "rows", "columns", "cells",
                    "title", "subtitle", "leading", "trailing", "actions"):
            walk_all(getattr(c, cle, None), predicate, out, seen)
        for v in list(c._values.values()):
            if isinstance(v, (ft.Control, list, tuple)):
                walk_all(v, predicate, out, seen)
    elif isinstance(c, (list, tuple)):
        for sub in c:
            walk_all(sub, predicate, out, seen)
    return out


def handler(c, name):
    return getattr(c, name, None) or c._values.get(name)


def modifier(champ, valeur):
    champ._values["value"] = valeur
    handler(champ, "on_change")(SimpleNamespace(control=champ))


appels = []
controle = apercu.apercu_fiche(DATA, on_edit=lambda: appels.append(1))
champs = walk_all(controle, lambda c: isinstance(c, ft.TextField), [])


def champ(valeur):
    return next(c for c in champs if c.value == valeur)


modifier(champ("b"), "nouvelle définition")
assert DATA["recto"][0]["lignes"][0][1] == "nouvelle définition"
modifier(champ("x : y"), "x : nouveau détail")
assert DATA["recto"][1]["items"][0] == {
    "terme": "x", "detail": "nouveau détail"}
modifier(champ("paragraphe"), "nouveau paragraphe")
assert DATA["recto"][2]["paragraphes"] == ["nouveau paragraphe"]
modifier(champ("attention initiale"), "nouvelle attention")
assert DATA["recto"][3]["texte"] == "nouvelle attention"
assert len(appels) == 4, appels
print("OK tableau, liste, paragraphe et attention éditables")

# La feuille doit avoir un seul défilement (celui de son conteneur parent).
# Les anciennes zones expand/scroll imbriquées pouvaient la laisser blanche.
structure = apercu.apercu_fiche(DATA, on_reorder=lambda: None)
assert structure.expand is not True
assert not walk_all(
    structure,
    lambda c: isinstance(c, ft.Column) and c.scroll == ft.ScrollMode.AUTO,
    [])
print("OK mise en page de l’aperçu sans défilements imbriqués")

# Sans callback, l’aperçu reste en lecture seule pour les autres usages.
lecture_seule = apercu.apercu_fiche(DATA)
assert not walk_all(lecture_seule, lambda c: isinstance(c, ft.TextField), [])
print("OK aperçu lecture seule conservé sans callback")
print("TOUS LES TESTS D’ÉDITION INLINE SONT PASSÉS")
