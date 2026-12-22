# -*- coding: utf-8 -*-
"""Personnalisation de l'application : nom affiché + icône de fenêtre.

Le nom et l'icône choisis sont stockés dans parametres.json
(%LOCALAPPDATA%/Fiches-Revision) — hors du dépôt, propres à chaque utilisateur.
Les icônes disponibles sont les PNG du dossier icones/.
"""
import os
import sys

import tkinter as tk

import parametres

DOSSIER = os.path.dirname(os.path.abspath(__file__))

# clé -> (libellé affiché)
ICONES = {
    "psi":     "Ψ Psychologie",
    "etoile":  "★ Étoile",
    "cerveau": "◉ Cerveau",
    "livre":   "▤ Livre",
    "idee":    "✦ Idée",
    "reseau":  "⌘ Réseau",
}
ICONE_DEFAUT = "psi"


def nom_app():
    """Nom personnalisé de l'application (défaut : Fiches-Revision)."""
    return parametres.charger().get("nom_app") or "Fiches-Révision"


def cle_icone():
    cle = parametres.charger().get("icone")
    return cle if cle in ICONES else ICONE_DEFAUT


def titre_fenetre(suffixe=""):
    """Titre complet de la fenêtre principale : « Nom — suffixe »."""
    base = nom_app()
    return f"{base} — {suffixe}" if suffixe else base


def appliquer(fenetre, cle=None):
    """Applique l'icône choisie à une fenêtre Tk (silencieux si absente)."""
    cle = cle or cle_icone()
    chemin = os.path.join(DOSSIER, "icones", f"{cle}.png")
    if not os.path.exists(chemin):
        return None
    try:
        img = tk.PhotoImage(file=chemin)
        fenetre.iconphoto(True, img)
        # garde une référence : Tk ne tolère pas la collecte de l'image
        fenetre._icone_ref = img
        return img
    except Exception:
        return None


def vignette(cle, taille=None):
    """PhotoImage de l'icône (pour les boutons de choix)."""
    chemin = os.path.join(DOSSIER, "icones", f"{cle}.png")
    if not os.path.exists(chemin):
        return None
    try:
        img = tk.PhotoImage(file=chemin)
        if taille:
            img = img.subsample(max(1, img.width() // taille),
                                max(1, img.height() // taille))
        return img
    except Exception:
        return None


def enregistrer(nom, cle):
    """Enregistre le nom et l'icône dans parametres.json."""
    p = parametres.charger()
    p["nom_app"] = (nom or "").strip() or "Fiches-Révision"
    if cle in ICONES:
        p["icone"] = cle
    parametres.sauvegarder(p)


if __name__ == "__main__":
    print(f"nom : {nom_app()} · icône : {cle_icone()}")
    for cle in ICONES:
        print(" ", cle, "->", os.path.join(
            DOSSIER, "icones", f"{cle}.png"),
            "OK" if os.path.exists(os.path.join(DOSSIER, "icones",
                                                f"{cle}.png")) else "ABSENT")
    sys.exit(0)
