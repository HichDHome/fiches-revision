# -*- coding: utf-8 -*-
"""Tests headless du lexique, de l'extracteur et de l'apprentissage adaptatif."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-intelligence-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import analyser_cours
import memoire
import psychologie
from apprentissage import (enregistrer_correction, enregistrer_decision,
                           profil, sauvegarder, _vide)
from fiche_flet import extraction


# --- Lexique et règle conservative ---------------------------------------
base = psychologie.profil_par_defaut()
assert psychologie.classer_entree(
    "Synapse", "Zone de contact entre deux neurones", base)["categorie"] == "important"
assert psychologie.classer_entree(
    "Buffon", "Naturalisme-transformisme", base)["categorie"] == "hors_sujet"
assert psychologie.classer_entree(
    "Cuisine", "Recette de cuisine italienne", base)["categorie"] == "hors_sujet"
assert psychologie.classer_entree(
    "Par exemple", "Expression latine", base)["categorie"] == "artifact"
assert psychologie.classer_entree(
    "TermeSansDefinition", "", base)["categorie"] == "a_verifier"
print("OK lexique, artefacts et termes ambigus conservés")

TEXTE = """Cours de psychologie
Synapse : Zone de contact entre deux neurones.
Cuisine : Recette de cuisine italienne.
Buffon : Naturalisme-transformisme.
TermeSansDefinition
Par exemple : Expression latine.
"""
res = analyser_cours.analyser(TEXTE)
termes_defs = {t for t, _d in res["definitions"]}
assert "Synapse" in termes_defs
assert "Cuisine" not in termes_defs
assert "Buffon" not in termes_defs
assert "Par exemple" not in termes_defs
assert "TermeSansDefinition" in res["termes"]
assert {d["terme"] for d in res["exclusions"]} >= {"Cuisine", "Buffon", "Par exemple"}
print("OK analyseur : exclusions ciblées et priorisation")

# --- Intégration dans une section numérotée -------------------------------
CASES = {"notions": True, "definitions": True, "theories": True,
         "auteurs": True, "courants": True}
extraction.MIN_DENSITE = 0
extraction.MAX_DENSITE = 10 ** 9
TEXTE_NUM = """1. DÉFINITIONS   à retenir
Synapse : Zone de contact entre deux neurones.
Cuisine : Recette de cuisine italienne.
Buffon : Naturalisme-transformisme.
TermeSansDefinition
"""
res_ext = extraction.analyser_en_sections(TEXTE_NUM, "cours.pdf", CASES)
section = next(s for s in res_ext["recto"] + res_ext["verso"]
               if s["titre"] == "Définitions")
lignes = section["lignes"]
assert ["Synapse", "Zone de contact entre deux neurones."] in lignes
assert ["TermeSansDefinition", ""] in lignes
assert all(ligne[0] not in {"Cuisine", "Buffon"} for ligne in lignes)
assert len(res_ext["exclusions_uniques"]) == 2
assert "écartée" in res_ext["journal"]
print("OK extraction numérotée filtrée sans supprimer les termes ambigus")

# --- Apprentissage depuis l'Encyclo et les décisions -------------------------
m = memoire.charger()
m["glossaire"] = {
    "synapse": {"terme": "Synapse", "definition": "Définition apprise encyclo.",
                "ue": "Neurosciences", "occurrences": 2, "type": "definition"},
    "nouvelle notion psy": {"terme": "Nouvelle notion psy",
                            "definition": "Notion psykologique apprise.",
                            "ue": "Cognition", "occurrences": 1,
                            "type": "definition"},
}
m["auteurs"] = {}
memoire.sauvegarder(m)
sauvegarder(_vide())
enregistrer_decision("cuisine", "definition", "exclure", ue="Général")
enregistrer_decision("buffon", "definition", "conserver", ue="Histoire")
p = profil(m)
assert p["termes"]["synapse"]["ue"] == "Neurosciences"
assert "cuisine" in p["exclusions"]
assert psychologie.classer_entree(
    "cuisine", "Recette de cuisine", p)["categorie"] == "hors_sujet"
# Une entrée explicitement conservée par l'utilisateur prime sur le mot-clé.
assert psychologie.classer_entree(
    "buffon", "Naturalisme-transformisme", p)["categorie"] == "important"
assert psychologie.classer_entree(
    "nouvelle notion psy", "Notion psykologique apprise.", p)["ue"] == "Cognition"
print("OK Encyclo et décisions humaines modifient le profil")

enregistrer_correction("ancien libellé", "Nouveau libellé", ue="Cognition")
p = profil(m)
assert "ancien libelle" in p["exclusions"]
assert psychologie.classer_entree(
    "nouveau libellé", "", p)["categorie"] == "important"
print("OK renommage appris et ancien libellé neutralisé")

# Le filtrage de section utilise les mêmes règles.
sec = {"type": "table", "lignes": [
    ["Cuisine", "Recette de cuisine"], ["Synapse", "Zone de contact entre neurones"],
    ["TermeSansDefinition", ""],]}
sec, exclusions = psychologie.filtrer_section(sec, p)
assert [l[0] for l in sec["lignes"]] == ["Synapse", "TermeSansDefinition"]
assert [e["terme"] for e in exclusions] == ["Cuisine"]
print("OK filtrage de section partagé avec le nettoyage")
print("TOUS LES TESTS D’INTELLIGENCE PSYCHOLOGIQUE SONT PASSÉS")
