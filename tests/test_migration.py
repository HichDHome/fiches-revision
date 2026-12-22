# -*- coding: utf-8 -*-
"""Tests de la migration de l’ancienne interface : cases de sources et
édition JSON brute de la fiche."""
import json
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-migration-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import recherche
from fiche_flet import app as app_flet

# ------------------------------------------------- cases de sources (recherche)
reg_fake = {"sources": {
    "source_a": {"type": "factice_a", "actif": True},
    "source_b": {"type": "factice_b", "actif": False},
}}
recherche.charger_sources = lambda: reg_fake
recherche.CONNECTEURS["factice_a"] = lambda req, cfg: [{"titre": "A"}]
recherche.CONNECTEURS["factice_b"] = lambda req, cfg: [{"titre": "B"}]

res = recherche.chercher("test")
assert list(res) == ["source_a"], res
res = recherche.chercher("test", ["source_b"])
assert list(res) == ["source_b"], res
res = recherche.chercher("test", ["source_a", "source_b"])
assert set(res) == {"source_a", "source_b"}, res
res = recherche.chercher("test", [])
assert list(res) == ["source_a"], res
print("OK cases de sources : le choix explicite prime sur « actif »")

# ------------------------------------------------- édition JSON brute (parser)
fiche = {"titre": "Ma fiche", "recto": [], "verso": []}
d, changements = app_flet.parser_fiche_json(json.dumps(fiche))
assert d["titre"] == "Ma fiche"
assert d["verso"] == []
print("OK parser_fiche_json accepte et normalise une fiche valide")

for mauvais in ("[1, 2, 3]", "{json cassé", ""):
    try:
        app_flet.parser_fiche_json(mauvais)
    except Exception:
        pass
    else:
        raise AssertionError(f"devrait être refusé : {mauvais!r}")
print("OK parser_fiche_json refuse tableau, JSON cassé et vide")

print("TOUS LES TESTS MIGRATION SONT PASSÉS")
