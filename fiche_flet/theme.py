# -*- coding: utf-8 -*-
"""
Palette commune de Fiches-Révision.

Source de vérité partagée par :
  - l'interface Flet (fenêtre de l'application) ;
  - l'aperçu live des fiches ;
  - (plus tard) le skin Rainmeter, via Variables.inc généré.

Les couleurs des SECTIONS viennent directement de generateur_docx.py :
l'aperçu est donc toujours fidèle au .docx généré.
"""
import os
import sys

import flet as ft

# ---------------------------------------------------------------- palette UI
BLEU = "#4960EE"        # couleur d'accent (boutons, titres)
TEAL = "#219991"        # accent secondaire (bordures « astuce »)
PAPIER = "#F8FAFF"      # fond de page (mode clair)
ENCRE = "#182742"       # texte principal
GRIS_TEXTE = "#69778F"  # texte secondaire
GRIS_LIGNE = "#DDE4F0"  # séparateurs, bordures de cartes
CARTE = "#FFFFFF"       # fond des cartes

# ------------------------------------------------- couleurs des sections docx
# réutilisées telles quelles : aperçu == rendu Word garanti
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from generateur_docx import COULEURS_SECTIONS, COULEUR_DEFAUT, couleur_section  # noqa: E402,F401

ATTENTION = "#C01E2D"   # bloc « attention »
BLEU_NUIT = "#1F3A5F"   # bandeau de titre de la fiche

# ------------------------------------------------------------- ombres douces
# épuré : ombres larges et très légères (pas d'effet « flottant » agressif)
OMBRE_CARTE = ft.BoxShadow(blur_radius=18, color="#12000000",
                           offset=ft.Offset(0, 4))
OMBRE_PAPIER = ft.BoxShadow(blur_radius=30, color="#1C000000",
                            offset=ft.Offset(0, 8))

# boutons : coins arrondis, hauteur confortable
STYLE_BOUTON = ft.ButtonStyle(
    shape=ft.RoundedRectangleBorder(radius=10),
    padding=ft.Padding(18, 10, 18, 10),
    elevation=1)


def dégradé_entete() -> ft.LinearGradient:
    """Dégradé bleu nuit → accent, pour les bandeaux (fiche, fenêtre)."""
    return ft.LinearGradient(
        colors=[hexc(BLEU_NUIT), hexc(BLEU)],
        begin=ft.Alignment(-1.0, -1.0), end=ft.Alignment(1.0, 1.0))


def hexc(c: str) -> str:
    """« 7B4A21 » → « #FF7B4A21 » (couleur Flet opaque)."""
    c = str(c).lstrip("#").upper()
    return f"#FF{c}" if len(c) == 6 else f"#{c}"


def bordure(epaisseur: float, couleur: str) -> ft.Border:
    """ft.border.all n'existe plus en Flet 1.x — équivalent 4 côtés."""
    cote = ft.BorderSide(epaisseur, couleur)
    return ft.Border(cote, cote, cote, cote)


def texte_sur(couleur_hex: str) -> str:
    """Blanc ou encre selon la luminosité du fond (bandeaux colorés)."""
    r, g, b = (int(couleur_hex[i:i + 2], 16) for i in (0, 2, 4))
    return "#FFFFFFFF" if (0.299 * r + 0.587 * g + 0.114 * b) < 150 \
        else "#FF182742"


def appliquer_theme(page: ft.Page) -> None:
    """Thème clair/sombre de l'application, palette Fiches-Révision."""
    page.theme = ft.Theme(
        color_scheme_seed=BLEU,
        font_family="Segoe UI",
    )
    page.dark_theme = ft.Theme(
        color_scheme_seed=BLEU,
        font_family="Segoe UI",
    )
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = PAPIER
