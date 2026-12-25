# -*- coding: utf-8 -*-
"""Tests headless de la progression, du QCM priorisé et de la base psy."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-progression-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import base_psychologie
import memoire
import psychologie
import progression
from apprentissage import profil
from revision import generer_questions


# Deux réussites consecutives acquis ; une erreur maintient la révision.
entree = progression.enregistrer_reponse(
    "Mémoire", "Cognition", True, quand="2026-01-01")
assert progression.statut(entree) == "en_cours"
entree = progression.enregistrer_reponse(
    "Mémoire", "Cognition", True, quand="2026-01-02")
assert progression.statut(entree) == "acquis"
entree = progression.enregistrer_reponse(
    "Mémoire", "Cognition", False, quand="2026-01-03")
assert progression.statut(entree) == "a_revoir"
assert not entree["acquis"]
entree = progression.enregistrer_reponse(
    "Mémoire", "Cognition", True, quand="2026-01-04")
assert progression.statut(entree) == "a_revoir"
entree = progression.enregistrer_reponse(
    "Mémoire", "Cognition", True, quand="2026-01-05")
assert progression.statut(entree) == "acquis"
print("OK règles de progression et réacquisition après une erreur")


glossaire = {
    "memoire": {"terme": "Mémoire", "ue": "Cognition",
                "definition": "Définition suffisamment longue de la mémoire."},
    "attention": {"terme": "Attention", "ue": "Cognition",
                  "definition": "Définition suffisamment longue de l'attention."},
    "synapse": {"terme": "Synapse", "ue": "Neurosciences",
                "definition": "Définition suffisamment longue de la synapse."},
}
resume = progression.resume_par_ue(glossaire, ue="Cognition")
assert resume["total"] == 2
assert resume["acquis"] == 1
assert resume["non_vus"] == 1
assert {e["terme"] for e in resume["entrees"]} == {"Mémoire", "Attention"}
assert set(progression.resumes_ues(glossaire)) == {"Cognition", "Neurosciences"}
print("OK résumés par UE et normalisation des termes accentués")


# La priorité est : erreur, non vu, en cours, acquis.
data_priorite = {"termes": {
    "a revoir": {"terme": "À revoir", "vues": 1, "erreurs": 1,
                 "acquis": False, "a_revoir": True},
    "en cours": {"terme": "En cours", "vues": 1, "erreurs": 0,
                 "acquis": False, "a_revoir": False},
    "acquis": {"terme": "Acquis", "vues": 2, "erreurs": 0,
               "acquis": True, "a_revoir": False},
}}
glossaire_priorite = {
    cle: {"terme": terme, "ue": "Cognition",
          "definition": f"Définition suffisamment longue pour {terme}."}
    for cle, terme in enumerate(("À revoir", "Non vu", "En cours", "Acquis"))
}
priorite = progression.ordre_priorite(glossaire_priorite, data_priorite)
assert priorite[psychologie.normaliser("À revoir")] == 0
assert priorite[psychologie.normaliser("Non vu")] == 1
assert priorite[psychologie.normaliser("En cours")] == 2
assert priorite[psychologie.normaliser("Acquis")] == 3
questions = generer_questions(
    glossaire_priorite, nombre=4, seed=4, priorite=priorite)
assert [q["terme"] for q in questions] == [
    "À revoir", "Non vu", "En cours", "Acquis"]
print("OK priorité du QCM : à revoir, non vus, en cours, acquis")


# La base est une source unique et l'injection ne remplace rien.
fusion, ajoutees, ignorees = base_psychologie.fusionner(
    {}, quand="2026-01-01")
assert len(ajoutees) == len(psychologie.LEXIQUE_TERMS)
assert not ignorees
assert fusion["synapse"]["source"] == base_psychologie.SOURCE
personnelle = {
    "memoire": {"terme": "Mémoire", "definition": "Définition personnelle",
                "ue": "UE perso", "type": "definition"}}
fusion, ajoutees, ignorees = base_psychologie.fusionner(
    personnelle, quand="2026-01-01")
assert fusion["memoire"]["definition"] == "Définition personnelle"
assert "mémoire" in ignorees
assert sum(psychologie.normaliser(e.get("terme") or cle) == "memoire"
           for cle, e in fusion.items()) == 1
print("OK injection de la base sans doublon ni écrasement")


memoire_data = memoire.charger()
memoire_data["glossaire"] = {}
memoire.sauvegarder(memoire_data)
premier = base_psychologie.injecter_dans_memoire(quand="2026-01-01")
second = base_psychologie.injecter_dans_memoire(quand="2026-01-02")
assert len(premier["ajoutees"]) == len(psychologie.LEXIQUE_TERMS)
assert not second["ajoutees"]
assert len(memoire.charger()["glossaire"]) == len(psychologie.LEXIQUE_TERMS)
# Le même glossaire alimente le profil adaptatif utilisé par l'extracteur.
profil_adaptatif = profil(memoire.charger())
assert profil_adaptatif["termes"]["synapse"]["ue"] == "Neurosciences"
print("OK persistance de la base et partage avec le profil d’extraction")


# Une session est persistée avec une seule écriture atomique.
appels = []
sauvegarder_originale = progression.sauvegarder
progression.sauvegarder = lambda data: appels.append(data)
try:
    progression.enregistrer_session([
        {"terme": "Test session", "ue": "Cognition", "correct": True},
        {"terme": "Test session", "ue": "Cognition", "correct": False},
    ], quand="2026-01-03")
finally:
    progression.sauvegarder = sauvegarder_originale
assert len(appels) == 1
assert appels[0]["termes"]["test session"]["erreurs"] == 1
print("OK enregistrement d’une session QCM en une seule écriture")

# --- Historique des sessions QCM ------------------------------------------
session = progression.enregistrer_session_resume([
    {"terme": "A", "ue": "Cognition", "correct": True},
    {"terme": "B", "ue": "Cognition", "correct": True},
    {"terme": "C", "ue": "Cognition", "correct": False},
], ue="Cognition", quand="2026-01-10")
assert session["total"] == 3 and session["correctes"] == 2
assert session["erreurs"] == 1 and session["pourcentage"] == 67
assert progression.enregistrer_session_resume([]) is None   # session vide ignorée
hist = progression.historique_sessions()
assert hist and hist[0]["ue"] == "Cognition"
assert progression.historique_sessions(limite=1) == hist[:1]
print("OK historique des sessions QCM (resume + limite)")

# --- Réinitialisation ------------------------------------------------------
# Recrée des termes (la session mockée plus haut n'a pas été écrite disque).
progression.enregistrer_reponse("Alpha", "Cognition", True)
progression.enregistrer_reponse("Beta", "Neurosciences", True)
assert progression.reinitialiser_terme("Alpha") is True
assert progression.reinitialiser_terme("Alpha") is False   # déjà effacé
data_apres = progression.charger()
assert "alpha" not in data_apres["termes"]
n = progression.reinitialiser_ue("Cognition")
assert n >= 1
data_apres = progression.charger()
assert all(e.get("ue") != "Cognition"
           for e in data_apres["termes"].values())
# L'autre UE est conservée.
assert any(e.get("ue") == "Neurosciences"
           for e in data_apres["termes"].values())
print("OK réinitialisation d’un terme et d’une UE")

# --- Mode « à revoir uniquement » ------------------------------------------
# Il faut au moins 4 définitions pour former les choix : on crée 4 notions
# « à revoir » (rang de priorité 0) et une acquise.
glossaire_revoir = {
    cle: {"terme": terme, "ue": "Cognition",
          "definition": f"Définition suffisamment longue pour {terme}."}
    for cle, terme in enumerate(
        ["Rev A", "Rev B", "Rev C", "Rev D", "Acquis X"])
}
data_revoir = {"termes": {
    # les clés doivent être les formes normalisées (minuscules)
    **{f"rev {lettre.lower()}": {"terme": f"Rev {lettre}", "vues": 1,
                                  "erreurs": 1, "acquis": False,
                                  "a_revoir": True}
       for lettre in "ABCD"},
    "acquis x": {"terme": "Acquis X", "vues": 2, "erreurs": 0,
                 "acquis": True, "a_revoir": False},
}}
priorite_revoir = progression.ordre_priorite(glossaire_revoir, data_revoir)
questions_revoir = generer_questions(
    glossaire_revoir, nombre=4, seed=4, priorite=priorite_revoir,
    a_revoir_seulement=True)
termes_revoir = {q["terme"] for q in questions_revoir}
assert termes_revoir == {"Rev A", "Rev B", "Rev C", "Rev D"}, termes_revoir
assert "Acquis X" not in termes_revoir
# Sans notions à revoir, la génération est vide.
questions_none = generer_questions(
    glossaire_revoir, nombre=4, seed=4, priorite={},
    a_revoir_seulement=True)
assert questions_none == []
print("OK mode QCM « à revoir uniquement »")
print("TOUS LES TESTS DE PROGRESSION ET DE BASE PSY SONT PASSÉS")
