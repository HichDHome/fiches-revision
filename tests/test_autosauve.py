# -*- coding: utf-8 -*-
"""Test headless : sauvegarde automatique à chaque modification, réutilisation
du JSON de la fiche ouverte, et suppression de catégorie persistante."""
import json
import os
import sys
import tempfile
import threading
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-auto-")
DOSSIER = tempfile.mkdtemp(prefix="fiches-auto-docs-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft

JSON_FICHE = os.path.join(DOSSIER, "fiche_x.json")
with open(os.path.join(DOSSIER, "fiche_x.docx"), "w") as f:
    f.write("factice")
with open(JSON_FICHE, "w", encoding="utf-8") as f:
    json.dump({
        "titre": "Fiche X", "sous_titre": "", "ue": "Général", "meta": {},
        "recto": [{"type": "table", "titre": "Définitions", "face": "recto",
                   "numero": 1, "colonnes": ["Terme", "Définition"],
                   "lignes": [["a", "b"]]}],
        "verso": []}, f, ensure_ascii=False)


class FakePage:
    def __init__(self):
        self.services = []
        self.overlay = []
        self.controls = []
        self.stack = []
        self.snackbars = []

    def add(self, *controls):
        self.controls.extend(controls)

    def update(self):
        pass

    def show_dialog(self, dlg):
        if isinstance(dlg, ft.SnackBar):
            self.snackbars.append(dlg)
        else:
            self.stack.append(dlg)

    def pop_dialog(self):
        if self.stack:
            self.stack.pop()


class ImmediateTimer:
    """Timer synchrone : l'aperçu différé s'exécute ImmediateTimer."""

    def __init__(self, interval, function, args=(), kwargs=None):
        self.function, self.args = function, args

    def start(self):
        self.function(*self.args)

    def cancel(self):
        pass


from fiche_flet import app

app._dossier_fiches = lambda: DOSSIER      # ne touche pas aux vraies fiches
page = FakePage()
app.main(page)
threading.Timer = ImmediateTimer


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


def clique(c, name="on_click"):
    h = handler(c, name)
    assert h is not None, f"handler {name} absent"
    h(None)


def lire_json():
    with open(JSON_FICHE, encoding="utf-8") as f:
        return json.load(f)


# 1. ouvrir la fiche depuis « Mes fiches »
btn = walk_all(page.controls, lambda c: isinstance(c, (ft.FilledButton, ft.OutlinedButton))
               and texte_de(c) == "Mes fiches", [])[0]
clique(btn)
dlg = page.stack[-1]
tuiles = walk_all(dlg, lambda c: isinstance(c, ft.ListTile), [])
cible = [t for t in tuiles if texte_de(handler(t, "title")) == "fiche_x"][0]
clique(cible)
assert not page.stack
print("OK fiche ouverte")

# 2. modifier une cellule : le JSON est réécrit immédiatement
cell = walk_all(page.controls, lambda c: isinstance(c, ft.TextField)
                and handler(c, "label") == "Définition"
                and texte_de(c) == "b", [])[0]
cell._values["value"] = "nouvelle définition"
handler(cell, "on_change")(SimpleNamespace(control=cell))
assert lire_json()["recto"][0]["lignes"][0][1] == "nouvelle définition"
assert not os.path.exists(JSON_FICHE + ".tmp"), "fichier temporaire résiduel"
assert os.path.exists(JSON_FICHE + ".bak"), "backup absent"
print("OK sauvegarde auto après édition d'une cellule")

# 3. modifier le titre : on réutilise le JSON de la fiche ouverte
f_titre = walk_all(page.controls, lambda c: isinstance(c, ft.TextField)
                   and handler(c, "label") == "Titre", [])[0]
f_titre._values["value"] = "Fiche X2"
handler(f_titre, "on_change")(SimpleNamespace(control=f_titre))
d = lire_json()
assert d["titre"] == "Fiche X2", d["titre"]
assert not os.path.exists(os.path.join(DOSSIER, "Fiche X2.json")), \
    "la sauvegarde auto a créé un nouveau fichier"
print("OK sauvegarde auto réutilise le JSON de la fiche ouverte")

# 4. modifier une cellule directement dans l’aperçu : même persistance
champ_apercu = walk_all(
    page.controls,
    lambda c: isinstance(c, ft.TextField)
    and handler(c, "label") is None
    and texte_de(c) == "nouvelle définition", [])[0]
champ_apercu._values["value"] = "modifié depuis l’aperçu"
handler(champ_apercu, "on_change")(
    SimpleNamespace(control=champ_apercu))
d = lire_json()
assert d["recto"][0]["lignes"][0][1] == "modifié depuis l’aperçu", d
print("OK édition inline dans l’aperçu persistée")

# 5. supprimer la catégorie : la suppression est persistée
corbeille = walk_all(page.controls, lambda c: isinstance(c, ft.IconButton)
                     and handler(c, "tooltip") == "Supprimer cette catégorie",
                     [])[0]
clique(corbeille)
dlg_conf = page.stack[-1]
btn_suppr = walk_all(dlg_conf.actions, lambda c: isinstance(c, ft.FilledButton)
                     and texte_de(c) == "Supprimer", [])[0]
clique(btn_suppr)
d = lire_json()
assert d["recto"] == [] and d["verso"] == [], d
print("OK suppression de catégorie persistée automatiquement")
print("TOUS LES TESTS AUTO-SAUVEGARDE SONT PASSÉS")
