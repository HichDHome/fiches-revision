# -*- coding: utf-8 -*-
"""Test de l'extracteur : nomenclature numérotée, termes seuls, densité."""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-extraction-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import memoire
from fiche_flet import extraction
import completion_wikipedia as cw
import wikipedia_suggestions as ws

CASES = {"notions": True, "definitions": True, "theories": True,
         "auteurs": True, "courants": True}

TEXTE = """CM — Psychopathologie
Violence et maladie mentale

1. CONCEPTS ET NOTIONS CLÉS   les idées centrales du cours
▸ Le comportement agressif engendre des problèmes d'intégration sociale
▸ Violence et maladie mentale : relation modeste mais significative.

2. DÉFINITIONS   à retenir telles quelles
Violence : Tout acte causant des blessures, tentative de suicide.
Dangerosité : Perception subjective.
TermeSansDefinition
PipeTerme | Définition pipe suffisamment longue pour le test.

3. SCHÉMA — DE LA DANGEROSITÉ À LA PRÉDICTION   à retenir visuellement
Dangerosité psychiatrique + Dangerosité criminologique → passage à l'acte.

8. PRÉCAUTIONS & PIÈGES À ÉVITER   erreurs fréquentes
▸ ⚠ Ne pas confondre dangerosité psychiatrique et criminologique.
"""

# --- nomenclature numérotée (sans enrichissement réseau) -------------------
extraction.MIN_DENSITE = 0
extraction.MAX_DENSITE = 10 ** 9
res = extraction.analyser_en_sections(TEXTE, "cours.pdf", CASES)
sections = res["recto"] + res["verso"]
titres = [s["titre"] for s in sections]
print("Sections :", titres)
assert "Concepts et notions clés" in titres
assert "Définitions" in titres
assert any(t.startswith("Schéma") for t in titres), titres
assert any("Précautions" in t for t in titres), titres
numeros = [s["numero"] for s in sections]
assert numeros == list(range(1, len(sections) + 1)), numeros
assert all(s.get("auto") for s in sections)
# répartition recto/verso en deux colonnes
assert len(res["recto"]) == 2 and len(res["verso"]) == 2

def table_titre(titre):
    return next(s for s in sections if s["titre"] == titre)

defs = table_titre("Définitions")
assert ["Violence", "Tout acte causant des blessures, tentative de suicide."] in defs["lignes"]
assert ["TermeSansDefinition", ""] in defs["lignes"], defs["lignes"]
assert ["PipeTerme", "Définition pipe suffisamment longue pour le test."] in defs["lignes"], defs["lignes"]
schema = next(s for s in sections if s["titre"].startswith("Schéma"))
assert schema["type"] == "texte" and schema["paragraphes"]
precautions = next(s for s in sections if "Précautions" in s["titre"])
assert precautions["type"] == "liste" and precautions["items"]
print("OK nomenclature numérotée, termes seuls, numérotation continue")

# --- repli générique : termes seuls ajoutés --------------------------------
TEXTE_GENERIQUE = """Cours de neurochimie
Neurone : Cellule excitable du système nerveux.
Synapse
PipeGen | Définition générique suffisamment longue pour le test.
"""
res2 = extraction.analyser_en_sections(TEXTE_GENERIQUE, "neuro.pdf", CASES)
sections2 = res2["recto"] + res2["verso"]
defs2 = next(s for s in sections2 if s["titre"] == "Définitions")
assert ["Synapse", ""] in defs2["lignes"], defs2["lignes"]
assert ["PipeGen", "Définition générique suffisamment longue pour le test."] in defs2["lignes"], defs2["lignes"]
print("OK termes seuls ajoutés en repli générique")

# --- sections sans rubrique reconnue et bloc attention ---------------------
TEXTE_ATTENTION = """1. OPINION PUBLIQUE   exemple
▸ Enquête « Schizophrénie » : vocabulaire péjoratif.
▸ 48 % des personnes interrogées jugent les personnes dangereuses.
▲ ATTENTION PARTICULIÈRE
À retenir : ne pas stigmatiser les personnes concernées.
"""
res3 = extraction.analyser_en_sections(TEXTE_ATTENTION, "attention.pdf", CASES)
sections3 = res3["recto"] + res3["verso"]
opinion = next(s for s in sections3 if s["titre"] == "Opinion publique")
assert opinion["type"] == "liste" and len(opinion["items"]) == 2
attention = next(s for s in sections3 if s["titre"] == "Attention particulière")
assert attention["type"] == "attention" and attention["texte"]
print("OK puces de section et bloc attention")

# --- une nouvelle extraction remplace les anciennes catégories auto -------
data = {"recto": [
    {"type": "table", "titre": "Définitions (à connaître)",
     "colonnes": ["Terme", "Définition"], "lignes": [["old", "ancien"]]},
    {"type": "table", "titre": "Mon résumé", "colonnes": ["Terme", "Définition"],
     "lignes": [["keep", "manuel"]]}],
    "verso": [{"type": "liste", "titre": "Courants",
               "items": [{"terme": "old", "detail": ""}]}]}
nouvelle = {"type": "table", "titre": "Définitions", "auto": True,
            "colonnes": ["Terme", "Définition"], "lignes": [["new", "nouveau"]]}
extraction.remplir_fiche(data, {"recto": [nouvelle], "verso": []}, {})
titres = [s["titre"] for s in data["recto"] + data["verso"]]
assert "Définitions (à connaître)" not in titres, titres
assert "Courants" not in titres, titres
assert "Mon résumé" in titres, titres
assert nouvelle in data["recto"]
print("OK anciennes catégories automatiques remplacées, manuel conservé")

# --- densité : la complétion s'arrête à la cible ---------------------------
import completion_wikipedia

data = {"ue": "Général", "recto": [
    {"type": "table", "titre": "Définitions", "face": "recto", "numero": 1,
     "colonnes": ["Terme", "Définition"],
     "lignes": [["TermeA", ""], ["TermeB", ""]]}], "verso": []}
ws.resume = lambda titre: (
    titre, "Définition Wikipédia suffisamment longue pour faire monter la densité.")
avant = memoire.densite_fiche(data)
completes, _intro, sources = cw.completer(
    data, densite_min=avant + 20, avec_sources=True)
apres = memoire.densite_fiche(data)
remplies = sum(1 for s in data["recto"] for l in s["lignes"] if l[1])
assert completes >= 1 and remplies >= 1
assert apres >= avant + 20
assert remplies == 1, f"la completion aurait dû s'arrêter à la cible : {remplies}"
print("OK enrichment Wikipédia stoppé à la densité cible")
print("TOUS LES TESTS EXTRACTION SONT PASSÉS")
