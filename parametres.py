# -*- coding: utf-8 -*-
"""
Paramètres locaux de Fiches-Revision (dossiers, UE, préférences).

Stockés dans %LOCALAPPDATA%\\Fiches-Revision\\parametres.json — hors du dépôt
git, comme la base mémoire : ce fichier ne contient jamais de contenu de
cours, seulement des chemins et des préférences.

CLI :
    python parametres.py                 # afficher les paramètres
    python parametres.py --dossier C:\\chemin\\des\\fiches
"""
import json
import os
import sys

from memoire import DOSSIER_DONNEES

FICHIER_PARAMETRES = os.path.join(DOSSIER_DONNEES, "parametres.json")

# UE par défaut (personnalisable via l'interface)
UES_DEFAUT = ["Général"]

DEFAUTS = {
    "version": 1,
    # dossier où sont lus/écrits les JSON de fiche et les .docx générés
    "dossier_fiches": os.path.dirname(os.path.abspath(__file__)),
    # dossier où extraire les textes de cours (PDF convertis en .txt)
    "dossier_cours": os.path.join(DOSSIER_DONNEES, "cours"),
    # Unités d'enseignement (classement des entrées, concepts, auteurs)
    "ues": list(UES_DEFAUT),
    # police par défaut si la mémoire n'a pas encore de suggestion
    "police_defaut": None,
    # discipline choisie au premier lancement (appli générique)
    "discipline": None,
    # personnalisation : nom affiché de l'appli + icône de fenêtre
    "nom_app": "Fiches-Révision",
    "icone": "psi",
}


def charger():
    """Charge parametres.json en complétant les clés manquantes."""
    p = dict(DEFAUTS)
    try:
        with open(FICHIER_PARAMETRES, encoding="utf-8") as f:
            p.update(json.load(f))
    except (OSError, json.JSONDecodeError):
        pass
    if not p.get("ues"):
        p["ues"] = list(UES_DEFAUT)
    # renommage de l'appli : l'ancien nom enregistré devient le nouveau
    if p.get("nom_app") in (None, "", "Psychodata"):
        p["nom_app"] = DEFAUTS["nom_app"]
    return p


def sauvegarder(p):
    os.makedirs(DOSSIER_DONNEES, exist_ok=True)
    with open(FICHIER_PARAMETRES, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=2)
    return FICHIER_PARAMETRES


def dossier_fiches():
    """Dossier effectif des fiches (créé si absent)."""
    d = charger()["dossier_fiches"]
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        d = os.path.dirname(os.path.abspath(__file__))
    return d


def dossier_cours():
    """Dossier effectif des textes de cours extraits (créé si absent)."""
    d = charger()["dossier_cours"]
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        d = DOSSIER_DONNEES
    return d


def ues():
    return list(charger()["ues"])


def ajouter_ue(nom):
    nom = nom.strip()
    if not nom:
        return False
    p = charger()
    if nom not in p["ues"]:
        p["ues"].append(nom)
        sauvegarder(p)
    return True


def supprimer_ue(nom):
    """Retire une UE de la liste (les entrées existantes restent, classées
    « orphelines » et réattribuables dans l'éditeur)."""
    p = charger()
    if nom in p["ues"] and nom not in UES_DEFAUT:
        p["ues"].remove(nom)
        sauvegarder(p)
        return True
    return False


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--dossier":
        p = charger()
        p["dossier_fiches"] = os.path.abspath(sys.argv[2])
        sauvegarder(p)
    p = charger()
    print(json.dumps(p, ensure_ascii=False, indent=2))
