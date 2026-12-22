# -*- coding: utf-8 -*-
"""Construction headless de l'app Flet + présence des boutons de scan."""
import os
import sys
import tempfile
from types import SimpleNamespace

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


from fiche_flet import app, logos

page = FakePage()
app.main(page)
print("APP OK, controls:", len(page.controls))


def parcourt(c, trouve):
    if isinstance(c, ft.Control):
        txt = getattr(c, "text", None) or getattr(c, "label", None)
        content = getattr(c, "content", None)
        if not txt and isinstance(content, str):
            txt = content
        if not txt and isinstance(c, ft.Text):
            txt = getattr(c, "value", None)
        if txt and any(k in str(txt) for k in
                       ("Scanner", "Enregistrer", "Mettre en page", "QCM",
                        "Nettoyer les entrées indésirables", "Base psychologie",
                        "Notions acquises", "Exporter en PDF", "Aperçu",
                        "PDF", "DOCX")):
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
assert any(t == "Scanner" for t in trouve), "badge Scanner absent"
assert any("Scanner mes fiches" in t for t in trouve), "bouton encyclo absent"
assert any("Mettre en page" in t for t in trouve), "bouton mise en page absent"
assert sum("Enregistrer" in t for t in trouve) >= 2, \
    "bouton Enregistrer au-dessus de l’aperçu absent"
assert any("QCM" in t for t in trouve), "bouton Réviser (QCM) absent"
assert any("Nettoyer les entrées indésirables" in t for t in trouve), \
    "bouton de nettoyage guidé absent"
assert any("Base psychologie" in t for t in trouve), \
    "bouton d’injection de la base psychologie absent"
assert any("Notions acquises" in t for t in trouve), \
    "tableau des notions acquises absent"
assert any(t == "PDF" for t in trouve), "badge PDF absent"


def texte_controle(c):
    for cle in ("text", "label", "value", "content"):
        valeur = c._values.get(cle)
        if isinstance(valeur, str):
            return valeur
        valeur = getattr(c, cle, None)
        if isinstance(valeur, str):
            return valeur
    return ""


def walk_controles(c, out, seen=None):
    if seen is None:
        seen = set()
    if isinstance(c, ft.Control):
        if id(c) in seen:
            return
        seen.add(id(c))
        out.append(c)
        for cle in ("content", "controls", "actions", "title", "subtitle",
                    "leading", "trailing"):
            walk_controles(getattr(c, cle, None), out, seen)
        for valeur in list(c._values.values()):
            if isinstance(valeur, (ft.Control, list, tuple)):
                walk_controles(valeur, out, seen)
    elif isinstance(c, (list, tuple)):
        for sub in c:
            walk_controles(sub, out, seen)


tous_controles = []
walk_controles(page.controls, tous_controles)
textes_vues = {texte_controle(c) for c in tous_controles
               if isinstance(c, ft.Text)}
assert {"Fiche de révision", "Encyclo psychologie",
        "Unités d’enseignement"} <= textes_vues
badges_cliques = [
    c for c in tous_controles
    if isinstance(c, ft.Container) and c.width == 110 and c.height == 72
    and (getattr(c, "on_click", None) or c._values.get("on_click"))
]
# 9 badges Fiche + 5 Encyclo + 3 UE, tous cliquables
assert len(badges_cliques) == 17, len(badges_cliques)
clics = []
badge_clic = logos._badge(
    ft.Icons.SCHOOL, "#FF00C989", "Test",
    action=lambda _=None: clics.append(True))
callback_badge = (getattr(badge_clic, "on_click", None)
                  or badge_clic._values.get("on_click"))
callback_badge(None)
assert clics == [True]
# Régression Flet : ces deux expansions masquaient tout le contenu Encyclo.
titre_glossaire = next(
    c for c in tous_controles
    if isinstance(c, ft.Text)
    and texte_controle(c) == "Glossaire appris (Encyclo)")
assert getattr(titre_glossaire, "expand", None) is not True
bandeau_test = logos.bandeau_encyclo(None)
colonne_titre = bandeau_test.content.controls[0].controls[0]
assert getattr(colonne_titre, "expand", None) is not True
lignes_apercu = [
    c for c in tous_controles
    if isinstance(c, ft.Row) and any(
        isinstance(sub, ft.Text)
        and "Aperçu Word" in texte_controle(sub)
        for sub in (c.controls or []))
]
assert len(lignes_apercu) == 1, len(lignes_apercu)
assert lignes_apercu[0].wrap is False, \
    "le wrap de la barre d’aperçu doit rester désactivé (régression blanc)"
print("UI OK, barre d’aperçu sans wrap")

# Ouvre réellement le tableau avec une base injectée dans les données temporaires.
import base_psychologie
base_psychologie.injecter_dans_memoire(quand="2026-01-01")
bouton_progression = next(
    c for c in tous_controles
    if isinstance(c, ft.TextButton) and texte_controle(c) == "Notions acquises")
callback = (getattr(bouton_progression, "on_click", None)
            or bouton_progression._values.get("on_click"))
callback(SimpleNamespace())
assert page.dialog is not None
controles_dialogue = []
walk_controles(page.dialog, controles_dialogue)
tables = [c for c in controles_dialogue if isinstance(c, ft.DataTable)]
assert tables and len(tables[0].rows) > 1
assert any("Notions acquises par UE" in texte_controle(c)
           for c in controles_dialogue)
print("UI OK, tableau des notions acquises par UE ouvert")
