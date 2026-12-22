# -*- coding: utf-8 -*-
"""Test headless : suppression d'une catégorie entière depuis sa tuile."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-cat-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
from fiche_flet import editeur


def section(titre, numero):
    return {"type": "table", "titre": titre, "face": "recto",
            "numero": numero, "colonnes": ["Terme", "Définition"],
            "lignes": [["terme", "définition assez longue pour le test"]]}


DATA = {"titre": "F", "recto": [section("À supprimer", 1),
                                section("À garder", 2)], "verso": []}


class FakePage:
    def __init__(self):
        self.stack = []

    def show_dialog(self, dlg):
        self.stack.append(dlg)

    def pop_dialog(self):
        if self.stack:
            self.stack.pop()

    def update(self):
        pass


page = FakePage()
appels = {"structure": 0}
ed = editeur.EditeurSections(
    get_data=lambda: DATA,
    on_contenu=lambda: None,
    on_structure=lambda: appels.__setitem__("structure",
                                            appels["structure"] + 1),
    page=page)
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


def clique(c, name="on_click"):
    h = handler(c, name)
    assert h is not None, f"handler {name} absent"
    h(None)


corbeilles = walk_all(ed.liste,
                      lambda c: isinstance(c, ft.IconButton)
                      and handler(c, "tooltip") == "Supprimer cette catégorie",
                      [])
assert len(corbeilles) == 2, len(corbeilles)
print("OK corbeille visible sur chaque tuile")

# 1. Annuler : la catégorie reste
clique(corbeilles[0])
assert page.stack, "confirmation non affichée"
dlg = page.stack[-1]
assert "À supprimer" in texte_de(dlg.title)
btn_annuler = walk_all(dlg.actions,
                       lambda c: texte_de(c) == "Annuler", [])[0]
clique(btn_annuler)
assert len(DATA["recto"]) == 2, "annulation a supprimé une catégorie"
print("OK annulation")

# 2. Confirmer : la catégorie entière disparaît
clique(corbeilles[0])
dlg = page.stack[-1]
btn_suppr = walk_all(dlg.actions,
                     lambda c: isinstance(c, ft.FilledButton)
                     and texte_de(c) == "Supprimer", [])[0]
avant = appels["structure"]
clique(btn_suppr)
assert len(DATA["recto"]) == 1
assert DATA["recto"][0]["titre"] == "À garder"
assert appels["structure"] > avant, "rebuild non déclenché"
assert not page.stack, "dialogue non refermé"
print("OK suppression de la catégorie entière")
print("TOUS LES TESTS CATÉGORIE SONT PASSÉS")
