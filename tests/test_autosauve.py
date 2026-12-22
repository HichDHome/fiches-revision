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


# 1. ouvrir la fiche depuis le badge « Mes fiches » du bandeau
btn = walk_all(page.controls, lambda c: isinstance(c, ft.Container)
               and getattr(c, "tooltip", None)
               == "Ouvrir, modifier ou supprimer une fiche", [])[0]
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

# 6. titres et réordonnancement dans l’aperçu : JSON et Word synchronisés
JSON_STRUCT = os.path.join(DOSSIER, "fiche_struct.json")
with open(os.path.join(DOSSIER, "fiche_struct.docx"), "w") as f:
    f.write("factice")
with open(JSON_STRUCT, "w", encoding="utf-8") as f:
    json.dump({
        "titre": "Structure", "sous_titre": "Sous", "ue": "Psy", "meta": {},
        "recto": [
            {"type": "table", "titre": "Section A", "sous_titre": "Sous A",
             "face": "recto", "numero": 1, "colonnes": ["Terme", "Définition"],
             "lignes": [["a", "b"]]},
            {"type": "texte", "titre": "Section B", "face": "recto",
             "numero": 2, "paragraphes": ["texte"]},
        ], "verso": []}, f, ensure_ascii=False)

btn = walk_all(page.controls, lambda c: isinstance(c, ft.Container)
               and getattr(c, "tooltip", None)
               == "Ouvrir, modifier ou supprimer une fiche", [])[0]
clique(btn)
dlg = page.stack[-1]
tuiles = walk_all(dlg, lambda c: isinstance(c, ft.ListTile), [])
cible = [t for t in tuiles if texte_de(handler(t, "title")) == "fiche_struct"][0]
clique(cible)

champ_titre = walk_all(
    page.controls,
    lambda c: isinstance(c, ft.TextField)
    and handler(c, "label") is None and texte_de(c) == "Structure", [])[0]
champ_titre._values["value"] = "Structure modifiée"
handler(champ_titre, "on_change")(SimpleNamespace(control=champ_titre))
with open(JSON_STRUCT, encoding="utf-8") as f:
    structure = json.load(f)
assert structure["titre"] == "Structure modifiée", structure
champ_form = walk_all(
    page.controls, lambda c: isinstance(c, ft.TextField)
    and handler(c, "label") == "Titre", [])[0]
assert texte_de(champ_form) == "Structure modifiée"
print("OK titre de l’aperçu synchronisé avec le formulaire et le JSON")

champ_ue = walk_all(
    page.controls,
    lambda c: isinstance(c, ft.TextField)
    and handler(c, "label") is None and texte_de(c) == "Psy", [])[0]
champ_ue._values["value"] = "Psychologie"
handler(champ_ue, "on_change")(SimpleNamespace(control=champ_ue))
with open(JSON_STRUCT, encoding="utf-8") as f:
    structure = json.load(f)
assert structure["ue"] == "Psychologie"
champ_ue_form = walk_all(
    page.controls, lambda c: isinstance(c, ft.Dropdown)
    and handler(c, "label") == "UE", [])[0]
assert handler(champ_ue_form, "value") == "Psychologie"
print("OK UE de l’aperçu synchronisée avec le formulaire")

champ_section = walk_all(
    page.controls,
    lambda c: isinstance(c, ft.TextField)
    and handler(c, "label") is None and texte_de(c) == "Section A", [])[0]
champ_section._values["value"] = "Section A modifiée"
handler(champ_section, "on_change")(SimpleNamespace(control=champ_section))
champ_sous_section = walk_all(
    page.controls,
    lambda c: isinstance(c, ft.TextField)
    and handler(c, "label") is None and texte_de(c) == "Sous A", [])[0]
champ_sous_section._values["value"] = "Nouveau sous-titre"
handler(champ_sous_section, "on_change")(
    SimpleNamespace(control=champ_sous_section))
with open(JSON_STRUCT, encoding="utf-8") as f:
    structure = json.load(f)
section_a = next(s for s in structure["recto"] if s["titre"] == "Section A modifiée")
assert section_a["sous_titre"] == "Nouveau sous-titre"
print("OK titre et sous-titre de catégorie éditables")

source = next(c for c in walk_all(
    page.controls, lambda c: isinstance(c, ft.Draggable), [])
    if c.data == {"face": "recto", "index": 0})
cible = next(c for c in walk_all(
    page.controls, lambda c: isinstance(c, ft.DragTarget), [])
    if c.data == {"face": "recto", "index": 1})
handler(cible, "on_accept")(SimpleNamespace(src=source))
with open(JSON_STRUCT, encoding="utf-8") as f:
    structure = json.load(f)
assert [s["titre"] for s in structure["recto"]] == ["Section B", "Section A modifiée"]
assert [s["numero"] for s in structure["recto"]] == [1, 2]
print("OK glisser-déposer persisté et renuméroté")

from generateur_docx import generate
from docx import Document
sortie_word = os.path.join(DOSSIER, "structure_word.docx")
generate(structure, sortie_word, base_fs=7.5)
xml = Document(sortie_word).element.body.xml
assert xml.find("SECTION B") < xml.find("SECTION A"), "ordre Word incorrect"
print("OK ordre des sections conservé dans le DOCX")

# transférer la première section du recto vers le verso vide
source = next(c for c in walk_all(
    page.controls, lambda c: isinstance(c, ft.Draggable), [])
    if c.data == {"face": "recto", "index": 0})
cible = next(c for c in walk_all(
    page.controls, lambda c: isinstance(c, ft.DragTarget), [])
    if c.data == {"face": "verso", "index": 0})
handler(cible, "on_accept")(SimpleNamespace(src=source))
with open(JSON_STRUCT, encoding="utf-8") as f:
    structure = json.load(f)
assert [s["titre"] for s in structure["recto"]] == ["Section A modifiée"]
assert [s["titre"] for s in structure["verso"]] == ["Section B"]
assert structure["verso"][0]["face"] == "verso"
assert structure["verso"][0]["numero"] == 1
print("OK glisser-déposer recto ↔ verso persisté")

# deuxième transfert vers une face déjà remplie, en fin de liste
source = next(c for c in walk_all(
    page.controls, lambda c: isinstance(c, ft.Draggable), [])
    if c.data == {"face": "recto", "index": 0})
cible = next(c for c in walk_all(
    page.controls, lambda c: isinstance(c, ft.DragTarget), [])
    if c.data == {"face": "verso", "index": 1})
handler(cible, "on_accept")(SimpleNamespace(src=source))
with open(JSON_STRUCT, encoding="utf-8") as f:
    structure = json.load(f)
assert structure["recto"] == []
assert [s["titre"] for s in structure["verso"]] == [
    "Section B", "Section A modifiée"]
assert [s["numero"] for s in structure["verso"]] == [1, 2]
print("OK dépôt recto ↔ verso dans une face remplie")
print("TOUS LES TESTS AUTO-SAUVEGARDE SONT PASSÉS")
