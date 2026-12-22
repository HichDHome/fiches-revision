# -*- coding: utf-8 -*-
"""Test de validation/migration des fiches JSON."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-validation-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fiche_flet import validation

ancien = {
    "titre": "Ancien",
    "recto": [
        {"type": "table", "titre": "Définitions",
         "colonnes": ["Terme", "Définition"],
         "lignes": [["a", None], "texte simple", ["b", "c"]]},
        {"type": "inconnu", "titre": "BAD"},
        "pas une section",
    ],
}

d, changements, avertissements = validation.normaliser_fiche(ancien)
assert changements > 0
assert d["verso"] == []
assert len(d["recto"]) == 1, d["recto"]
s = d["recto"][0]
assert s["face"] == "recto" and s["numero"] == 1
assert s["lignes"] == [["a", ""], ["texte simple"], ["b", "c"]], s["lignes"]
assert any("type inconnu" in a for a in avertissements)
assert any("invalide" in a for a in avertissements)
print("OK migration d'une fiche ancienne")

d2, c2, a2 = validation.normaliser_fiche(["pas", "un", "dict"])
assert a2, "fiche non objet non signalée"

d3, c3, a3 = validation.normaliser_fiche({"recto": "pas une liste", "verso": []})
assert a3, "recto non liste non signalé"
print("OK structure invalide signalée")
print("TOUS LES TESTS VALIDATION SONT PASSÉS")
