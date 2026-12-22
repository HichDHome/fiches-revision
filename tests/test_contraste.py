# -*- coding: utf-8 -*-
"""Test headless : le corps de l’aperçu reste lisible sur le papier clair."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-contraste-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
from fiche_flet import apercu, theme


def walk(c, predicate, out, seen=None):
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
            walk(getattr(c, cle, None), predicate, out, seen)
        for v in list(c._values.values()):
            if isinstance(v, (ft.Control, list, tuple)):
                walk(v, predicate, out, seen)
    elif isinstance(c, (list, tuple)):
        for sub in c:
            walk(sub, predicate, out, seen)
    return out


def encre(couleur):
    return couleur in (theme.ENCRE, theme.hexc(theme.ENCRE))


# Cellules de tableau : pas de texte hérité du thème sombre.
table = apercu.corps_table(
    {"colonnes": ["Terme", "Définition"],
     "lignes": [["a", "b"]]}, "#FF7B4A21")
tables = walk(table, lambda c: isinstance(c, ft.DataTable), [])
assert len(tables) == 1
for row in tables[0].rows:
    for cell in row.cells:
        assert encre(cell.content.color), cell.content.color
print("OK cellules de tableau encre sombre")

# Listes et paragraphes : y compris les segments en gras.
liste = apercu.corps_liste(
    {"items": [{"terme": "x", "detail": "y"}, "z"]}, "#FF7B4A21")
textes = walk(liste, lambda c: isinstance(c, ft.Text), [])
assert textes
for texte in textes:
    assert encre(texte.color), texte.color
    for span in texte.spans or []:
        assert encre(span.style.color), span.style.color
print("OK listes et segments en gras encre sombre")

texte = apercu.corps_texte({"paragraphes": ["paragraphe"]})
textes = walk(texte, lambda c: isinstance(c, ft.Text), [])
assert len(textes) == 1 and encre(textes[0].color)
print("OK paragraphes encre sombre")
print("TOUS LES TESTS DE CONTRASTE SONT PASSÉS")
