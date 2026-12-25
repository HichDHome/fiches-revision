# -*- coding: utf-8 -*-
"""Test : aucun DataRow ne doit avoir un nombre de cellules différent du
nombre de DataColumns, y compris avec des données de tableau irrégulières."""
import json
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
# Isoler les données de la machine réelle (mémoire, paramètres…)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-table-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
from fiche_flet import apercu


def texte_de(c):
    if c is None:
        return ""
    if isinstance(c, str):
        return c
    for cle in ("content", "text", "value", "label"):
        v = getattr(c, cle, None)
        if isinstance(v, str):
            return v
        if isinstance(v, ft.Control):
            return texte_de(v)
        if hasattr(c, "_values"):
            v = c._values.get(cle)
            if isinstance(v, str):
                return v
            if isinstance(v, ft.Control):
                return texte_de(v)
    return ""


def tables_de(controle, out, seen=None):
    if seen is None:
        seen = set()
    if isinstance(controle, ft.Control):
        if id(controle) in seen:
            return out
        seen.add(id(controle))
        if isinstance(controle, ft.DataTable):
            out.append(controle)
        for cle in ("content", "controls", "title", "subtitle", "leading",
                    "trailing", "actions", "rows", "columns"):
            tables_de(getattr(controle, cle, None), out, seen)
        for v in list(controle._values.values()):
            if isinstance(v, (ft.Control, list, tuple)):
                tables_de(v, out, seen)
    elif isinstance(controle, (list, tuple)):
        for sub in controle:
            tables_de(sub, out, seen)
    return out


def verifie(controle,seen=None, compte=None):
    if seen is None:
        seen = set()
    if compte is None:
        compte = [0]
    if isinstance(controle, ft.Control):
        if id(controle) in seen:
            return compte
        seen.add(id(controle))
        if isinstance(controle, ft.DataTable):
            compte[0] += 1
            n = len(controle.columns)
            for row in controle.rows:
                assert len(row.cells) == n, \
                    f"DataRow de {len(row.cells)} cellules pour {n} colonnes"
        for cle in ("content", "controls", "title", "subtitle", "leading",
                    "trailing", "actions", "rows", "columns"):
            verifie(getattr(controle, cle, None), seen, compte)
        for v in list(controle._values.values()):
            if isinstance(v, (ft.Control, list, tuple)):
                verifie(v, seen, compte)
    elif isinstance(controle, (list, tuple)):
        for sub in controle:
            verifie(sub, seen, compte)
    return compte


# 1. données volontairement irrégulières
RAGE = {
    "titre": "Ragged", "recto": [
        {"type": "table", "titre": "T", "face": "recto", "numero": 1,
         "colonnes": ["Terme", "Définition"],
         "lignes": [["court"], ["long", "ok", "trop"], [], "texte simple",
                    [None, "x"]]},
        {"type": "table", "titre": "Una Colonne", "face": "recto",
         "numero": 2, "colonnes": ["Seulement"],
         "lignes": [["a", "b"], []]},
    ], "verso": []}
compte = verifie(apercu.apercu_fiche(RAGE))
assert compte[0] == 2, compte
print("OK tableau irrégulier normalisé :", compte[0], "tables validées")

# 1bis. pas de première ligne vide : l'en-tête est porté par les colonnes,
# les lignes entièrement vides sont masquées
tables = tables_de(apercu.apercu_fiche(RAGE), [])
assert [len(t.rows) for t in tables] == [4, 1], [len(t.rows) for t in tables]
for t in tables:
    for row in t.rows:
        textes = [texte_de(getattr(cell, "content", None))
                  for cell in row.cells]
        assert any(x.strip() for x in textes), "ligne vide affichée"
simple = {"titre": "S", "recto": [
    {"type": "table", "titre": "T", "face": "recto", "numero": 1,
     "colonnes": ["Terme", "Définition"], "lignes": [["a", "b"]]}],
    "verso": []}
t = tables_de(apercu.apercu_fiche(simple), [])[0]
assert len(t.rows) == 1, "une DataRow d'en-tête a été ajouté"
labels = [texte_de(getattr(col, "label", None)) for col in t.columns]
assert labels == ["Terme", "Définition"], labels
print("OK en-tête par les colonnes, aucune ligne vide en tête")

print("TOUS LES TESTS TABLE SONT PASSÉS")
