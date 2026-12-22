# -*- coding: utf-8 -*-
"""Construction headless de l'app Flet + présence des boutons de scan."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-ui-")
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


from fiche_flet import app

page = FakePage()
app.main(page)
print("APP OK, controls:", len(page.controls))


def parcourt(c, trouve):
    if isinstance(c, ft.Control):
        txt = getattr(c, "text", None) or getattr(c, "label", None)
        content = getattr(c, "content", None)
        if not txt and isinstance(content, str):
            txt = content
        if txt and any(k in str(txt) for k in
                       ("Scanner", "Enregistrer", "Mettre en page", "QCM",
                        "Nettoyer les entrées indésirables")):
            trouve.append(str(txt))
        parcourt(content, trouve)
        for sub in getattr(c, "controls", None) or []:
            parcourt(sub, trouve)
    elif isinstance(c, (list, tuple)):
        for sub in c:
            parcourt(sub, trouve)


trouve = []
parcourt(page.controls, trouve)
print("BOUTONS SCAN:", trouve)
assert any("Scanner avec Wikipédia" in t for t in trouve), "bouton fiche absent"
assert any("Scanner mes fiches" in t for t in trouve), "bouton encyclo absent"
assert any("Mettre en page" in t for t in trouve), "bouton mise en page absent"
assert sum("Enregistrer" in t for t in trouve) >= 2, \
    "bouton Enregistrer au-dessus de l’aperçu absent"
assert any("QCM" in t for t in trouve), "bouton Réviser (QCM) absent"
assert any("Nettoyer les entrées indésirables" in t for t in trouve), \
    "bouton de nettoyage guidé absent"
print("UI OK")
