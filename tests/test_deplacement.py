# -*- coding: utf-8 -*-
"""Test headless : catégorie qui reste dépliée pendant les modifications
et déplacement d'une ligne de tableau vers une autre catégorie."""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-depl-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
from fiche_flet import editeur


def table(titre, numero, colonnes, lignes, face="recto"):
    return {"type": "table", "titre": titre, "face": face, "numero": numero,
            "colonnes": colonnes, "lignes": lignes}


DATA = {"titre": "F", "recto": [
    table("Cat A", 1, ["Terme", "Définition"], [["l1", "d1"], ["l2", "d2"]]),
    table("Cat B", 2, ["Terme", "Définition", "Note"], [["b1", "db", "nb"]]),
], "verso": [
    table("Cat C", 1, ["Terme", "Définition"], [], face="verso"),
]}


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
messages = []
ed = editeur.EditeurSections(
    get_data=lambda: DATA, on_contenu=lambda: None,
    on_structure=lambda: None, page=page,
    notifier=lambda msg, erreur=False: messages.append(msg))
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


def tuiles_ouverts():
    return walk_all(ed.liste, lambda c: isinstance(c, ft.ExpansionTile), [])


# 1. la catégorie reste dépliée après reconstruction
t = tuiles_ouverts()
assert len(t) == 3 and not t[0].expanded
handler(t[0], "on_change")(SimpleNamespace(
    control=SimpleNamespace(expanded=True)))
assert id(DATA["recto"][0]) in ed.ouverts
ed.rebuild()
t = tuiles_ouverts()
assert t[0].expanded is True and t[1].expanded is False
print("OK état déplié mémorisé")

# 2. modification structurelle : la catégorie ne se referme pas
ed._changer_couleur(DATA["recto"][0], "2E7D32")
t = tuiles_ouverts()
assert t[0].expanded is True, "catégorie refermée après modification"
print("OK catégorie reste ouverte après modification de couleur")

# 3. repli manuel : l'état suit
handler(t[0], "on_change")(SimpleNamespace(
    control=SimpleNamespace(expanded=False)))
ed.rebuild()
assert not tuiles_ouverts()[0].expanded
print("OK repli manuel pris en compte")

# 4. déplacement d'une ligne vers une autre catégorie
ed._deplacer_ligne_vers(DATA["recto"][0], 0)
assert page.stack, "dialogue de destination absent"
dlg = page.stack[-1]
cibles = [c for c in walk_all(dlg, lambda c: isinstance(c, ft.ListTile), [])
          ]
titres = [texte_de(handler(c, "title")) for c in cibles]
assert "Cat B" in titres and "Cat C" in titres, titres
cible_b = cibles[titres.index("Cat B")]
handler(cible_b, "on_click")(None)
assert DATA["recto"][0]["lignes"] == [["l2", "d2"]], DATA["recto"][0]["lignes"]
cat_b = DATA["recto"][1]
assert len(cat_b["lignes"]) == 2
assert cat_b["lignes"][1] == ["l1", "d1", ""], cat_b["lignes"][1]
assert any("déplacée" in m for m in messages), messages
assert not page.stack
print("OK ligne déplacée de Cat A vers Cat B (complétée sur 3 colonnes)")

# 5. pas d'autre tableau : message, pas de dialogue
DATA2 = {"titre": "F2", "recto": [
    table("Seule", 1, ["A", "B"], [["x", "y"]])], "verso": []}
page2 = FakePage()
messages2 = []
ed2 = editeur.EditeurSections(
    get_data=lambda: DATA2, on_contenu=lambda: None,
    on_structure=lambda: None, page=page2,
    notifier=lambda msg, erreur=False: messages2.append(msg))
ed2.construire()
ed2._deplacer_ligne_vers(DATA2["recto"][0], 0)
assert not page2.stack and messages2, (page2.stack, messages2)
print("OK message quand aucune destination")
print("TOUS LES TESTS DÉPLACEMENT/SECTION SONT PASSÉS")
