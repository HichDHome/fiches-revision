# -*- coding: utf-8 -*-
"""Test de la multi-sélection et de la suppression groupée des lignes."""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-multi-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
from fiche_flet import editeur

DATA = {"titre": "F", "recto": [
    {"type": "table", "titre": "Définitions", "face": "recto", "numero": 1,
     "colonnes": ["Terme", "Définition"],
     "lignes": [["a", "définition a"], ["b", "définition b"],
                ["c", "définition c"]]}], "verso": []}
sec = DATA["recto"][0]

ed = editeur.EditeurSections(
    get_data=lambda: DATA, on_contenu=lambda: None,
    on_structure=lambda: None)
ed.construire()


def handler(c, name):
    return getattr(c, name, None) or c._values.get(name)


def texte_de(c):
    for cle in ("content", "text", "value"):
        v = c._values.get(cle)
        if isinstance(v, str):
            return v
        v = getattr(c, cle, None)
        if isinstance(v, str):
            return v
    return ""


def walk_all(c, predicate, out, seen=None):
    if seen is None:
        seen = set()
    if isinstance(c, ft.Control):
        if id(c) in seen:
            return out
        seen.add(id(c))
        if predicate(c):
            out.append(c)
        for cle in ("content", "controls", "title", "subtitle", "leading",
                    "trailing", "actions"):
            walk_all(getattr(c, cle, None), predicate, out, seen)
        for v in list(c._values.values()):
            if isinstance(v, (ft.Control, list, tuple)):
                walk_all(v, predicate, out, seen)
    elif isinstance(c, (list, tuple)):
        for sub in c:
            walk_all(sub, predicate, out, seen)
    return out


cases = walk_all(ed.liste, lambda c: isinstance(c, ft.Checkbox), [])
assert len(cases) == 3, len(cases)
btn_suppr = walk_all(ed.liste, lambda c: texte_de(c) == "Supprimer la sélection",
                     [])[0]
assert handler(btn_suppr, "disabled") is True

# sélectionner les lignes 0 et 2
for i in (0, 2):
    cases[i]._values["value"] = True
    handler(cases[i], "on_change")(SimpleNamespace(control=cases[i]))
assert handler(btn_suppr, "disabled") is not True
handler(btn_suppr, "on_click")(None)
assert sec["lignes"] == [["b", "définition b"]], sec["lignes"]
print("OK suppression groupée de deux lignes sélectionnées")
print("TOUS LES TESTS MULTISÉLECTION SONT PASSÉS")
