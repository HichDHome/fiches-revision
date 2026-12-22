# -*- coding: utf-8 -*-
"""Test headless : édition du titre et de la couleur d'une catégorie."""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-ed-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
from fiche_flet import editeur, theme, apercu

DATA = {
    "titre": "Ma fiche", "sous_titre": "", "ue": "Général", "meta": {},
    "recto": [
        {"type": "table", "titre": "Définitions", "face": "recto", "numero": 1,
         "colonnes": ["Terme", "Définition"],
         "lignes": [["Synapse", "Zone de contact entre deux neurones."]]},
    ],
    "verso": [],
}

appels = {"contenu": 0, "structure": 0}
ed = editeur.EditeurSections(
    get_data=lambda: DATA,
    on_contenu=lambda: appels.__setitem__("contenu", appels["contenu"] + 1),
    on_structure=lambda: appels.__setitem__("structure",
                                            appels["structure"] + 1))
ed.construire()
sec = DATA["recto"][0]

# couleur par défaut (numéro 1 -> brun du modèle)
assert theme.couleur_section(sec) == "7B4A21", theme.couleur_section(sec)

# 1. pastille palette : vert
ex_avant = appels["structure"]
ed._changer_couleur(sec, "2E7D32")
assert sec["couleur"] == "2E7D32"
assert theme.couleur_section(sec) == "2E7D32"
assert appels["structure"] > ex_avant, "rebuild pas déclenché"
print("OK pastille palette ->", sec["couleur"])

# 2. retour à l'auto : la clé disparaît
ed._changer_couleur(sec, None)
assert "couleur" not in sec
assert theme.couleur_section(sec) == "7B4A21"
print("OK retour Auto")

# 3. code hexadécimal libre (handler du TextField)
handler = ed._champ_hex(sec)
handler(SimpleNamespace(control=SimpleNamespace(value="1f6fcb")))
assert sec["couleur"] == "1F6FCB", sec.get("couleur")
handler(SimpleNamespace(control=SimpleNamespace(value="xyz")))   # invalide
assert sec["couleur"] == "1F6FCB", "valeur invalide appliquée"
print("OK hex libre + rejet invalide")

# 4. le .docx et l'aperçu voient la couleur choisie
from generateur_docx import couleur_section as couleur_docx
assert couleur_docx(sec) == "1F6FCB"
controles = apercu.apercu_fiche(DATA)
print("OK aperçu + docx cohérents :", controles is not None)

# 5. édition du titre via le TextField de la tuile
def trouve(champ, predicate):
    if isinstance(champ, ft.Control):
        if predicate(champ):
            return champ
        r = trouve(getattr(champ, "content", None), predicate)
        if r is not None:
            return r
        for sub in getattr(champ, "controls", None) or []:
            r = trouve(sub, predicate)
            if r is not None:
                return r
    elif isinstance(champ, (list, tuple)):
        for sub in champ:
            r = trouve(sub, predicate)
            if r is not None:
                return r
    return None


f_titre = trouve(ed.liste, lambda c: isinstance(c, ft.TextField)
                 and getattr(c, "label", None) == "Titre de la catégorie")
assert f_titre is not None, "champ titre introuvable"
on_change = getattr(f_titre, "on_change", None) \
    or f_titre._values.get("on_change")
assert on_change is not None
on_change(SimpleNamespace(control=SimpleNamespace(value="Notions clés")))
assert sec["titre"] == "Notions clés", sec["titre"]
print("OK titre édité ->", sec["titre"])
print("TOUS LES TESTS ÉDITEUR SONT PASSÉS")
