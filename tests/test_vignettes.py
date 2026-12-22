# -*- coding: utf-8 -*-
"""Test : miniatures PDF/TXT/DOCX et double-clic d'ouverture (simulé)."""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-vignettes-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
from fiche_flet import vignettes

TMP = tempfile.mkdtemp(prefix="fiches-docs-vignettes-")

# --- generation des miniatures ---------------------------------------------
import pymupdf

pdf = os.path.join(TMP, "cours.pdf")
doc = pymupdf.open()
page = doc.new_page()
page.insert_text((72, 72), "Cours de psychologie")
doc.save(pdf)
doc.close()

png = vignettes.png_apercu(pdf)
assert png and png.startswith(b"\x89PNG"), "miniature PDF absente"

txt = os.path.join(TMP, "notes.txt")
with open(txt, "w", encoding="utf-8") as f:
    f.write("La conscience est un phenomenes a etudier en elle-meme.")
png = vignettes.png_apercu(txt)
assert png and png.startswith(b"\x89PNG"), "miniature TXT absente"

import docx

dcx = os.path.join(TMP, "cours.docx")
d = docx.Document()
d.add_paragraph("Introduction au behavioraliste")
d.save(dcx)
png = vignettes.png_apercu(dcx)
assert png and png.startswith(b"\x89PNG"), "miniature DOCX absente"

one = os.path.join(TMP, "notes.one")
with open(one, "wb") as f:
    f.write(b"factice")
assert vignettes.png_apercu(one) is None
assert vignettes.png_apercu(os.path.join(TMP, "absent.pdf")) is None
print("OK miniatures PDF/TXT/DOCX + placeholders")


# --- integration dans l'app : galerie + double-clic ------------------------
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


class SyncThread:
    def __init__(self, target=None, args=(), daemon=None, **kw):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


import threading

from fiche_flet import app

page = FakePage()
app.main(page)
threading.Thread = SyncThread

ouverts = []
os.startfile = lambda p: ouverts.append(p)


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


picker = page.services[0]
event = SimpleNamespace(files=[SimpleNamespace(path=pdf),
                               SimpleNamespace(path=txt)])
handler(picker, "on_result")(event)

detclics = walk_all(
    page.controls,
    lambda c: isinstance(c, ft.GestureDetector)
    and handler(c, "tooltip") == "Double-clic pour ouvrir et consulter",
    [])
assert len(detclics) == 2, len(detclics)
print("OK deux miniatures nommées avec double-clic")

handler(detclics[0], "on_double_tap")(SimpleNamespace())
assert ouverts == [pdf], ouverts
print("OK double-clic ouvre le document sélectionné")

# --- suppression d'un document depuis sa miniature ------------------------
boutons_suppr = walk_all(
    page.controls,
    lambda c: isinstance(c, ft.IconButton)
    and handler(c, "tooltip") == "Supprimer le document", [])
assert len(boutons_suppr) == 2, len(boutons_suppr)
handler(boutons_suppr[0], "on_click")(SimpleNamespace())
assert page.stack and os.path.exists(pdf), "confirmation absente"
dlg = page.stack[-1]
btn_annuler = walk_all(dlg.actions, lambda c: texte_de(c) == "Annuler", [])[0]
handler(btn_annuler, "on_click")(SimpleNamespace())
assert not page.stack and os.path.exists(pdf), "annulation a supprimé le fichier"
print("OK confirmation et annulation de la suppression")

handler(boutons_suppr[0], "on_click")(SimpleNamespace())
dlg = page.stack[-1]
btn_suppr = walk_all(
    dlg.actions,
    lambda c: isinstance(c, ft.FilledButton) and texte_de(c) == "Supprimer",
    [])[0]
handler(btn_suppr, "on_click")(SimpleNamespace())
assert not os.path.exists(pdf), "le fichier source n'a pas été supprimé"
assert os.path.exists(txt), "l'autre document a été supprimé"
restants = walk_all(
    page.controls,
    lambda c: isinstance(c, ft.GestureDetector)
    and handler(c, "tooltip") == "Double-clic pour ouvrir et consulter", [])
assert len(restants) == 1, len(restants)
print("OK suppression du fichier source et de sa miniature")
print("TOUS LES TESTS VIGNETTES SONT PASSÉS")
