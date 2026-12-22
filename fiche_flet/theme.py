# -*- coding: utf-8 -*-
"""
Palette commune de Fiches-Révision.

Deux identités :
  - l'application (fenêtre, cartes, boutons) adopte le look sombre du
    panneau de bureau Ziskbit (fond #1B1F2E, cartes #232838, accent
    #7C8BFF) ;
  - l'aperçu de la fiche reste un « papier » clair, fidèle au .docx
    (bandes de sections, filets et textes sombres inchangés).

Source de vérité partagée par l'interface Flet et l'aperçu live.
"""
import os
import sys

import flet as ft

# ---------------------------------------------------------------- palette UI
# Sombre, inspirée de ZiskbitPanel.ini (mode sombre du panneau de bureau)
FOND = "#1B1F2E"        # fond de fenêtre
PANEL = "#232838"       # cartes
PANEL_HAUT = "#2A3044"  # cartes imbriquées / rangées
TEXTE = "#E8EAF2"       # texte principal
MUTED = "#9AA3B8"       # texte secondaire
ACCENT = "#7C8BFF"      # accent (boutons, titres, progression)
LIGNE = "#363E55"       # filet / bordure sur fond sombre
VERT = "#3FBF8F"        # accent secondaire (teal du panneau)
DANGER = "#F0798F"      # suppression / erreur
RAYON_CARTE = 18         # rayon commun des cartes des trois vues
ESPACEMENT_GRILLE = 16   # gouttière verticale et horizontale commune
HAUTEUR_MIN_CARTE = 520  # équilibre visuel des colonnes principales
DEGRADE_BANDEAU = ("#493D9E", "#276FB9", "#168C8C")

# ------------------------------------------------- couleurs des sections docx
# réutilisées telles quelles : aperçu == rendu Word garanti
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from generateur_docx import COULEURS_SECTIONS, COULEUR_DEFAUT, couleur_section  # noqa: E402,F401

# ------------------------------------------------ palette « papier » (aperçu)
# conservée pour le rendu fidèle de la fiche dans l'aperçu
PAPIER = "#F8FAFF"      # fond de page (mode clair, héritage)
CARTE = "#FFFFFF"       # feuille de fiche dans l'aperçu
ENCRE = "#182742"       # texte principal sur papier
GRIS_TEXTE = "#69778F"  # texte secondaire sur papier
GRIS_LIGNE = "#DDE4F0"  # filets sur papier
BLEU = "#4960EE"        # accent du bandeau de fiche (docx)
TEAL = "#219991"        # accent secondaire du bandeau de fiche
ATTENTION = "#C01E2D"   # bloc « attention » sur papier clair
BLEU_NUIT = "#1F3A5F"   # bandeau de titre de la fiche (docx)

# ------------------------------------------------------------- ombres douces
OMBRE_CARTE = ft.BoxShadow(blur_radius=18, color="#12000000",
                           offset=ft.Offset(0, 4))
OMBRE_PAPIER = ft.BoxShadow(blur_radius=30, color="#1C000000",
                            offset=ft.Offset(0, 8))
# ombres pour l'interface sombre
OMBRE_CARTE_SOMBRE = ft.BoxShadow(blur_radius=24, color="#80000000",
                                  offset=ft.Offset(0, 8))
OMBRE_PAPIER_SOMBRE = ft.BoxShadow(blur_radius=36, color="#90000000",
                                   offset=ft.Offset(0, 12))

# Boutons : une même géométrie, trois niveaux de hiérarchie.
RAYON_BOUTON = 12
PADDING_BOUTON = ft.Padding(14, 9)
STYLE_BOUTON = ft.ButtonStyle(
    shape=ft.RoundedRectangleBorder(radius=RAYON_BOUTON),
    padding=PADDING_BOUTON, elevation=1)


def style_bouton_primaire():
    """Action principale : accent plein et texte contrasté."""
    return ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=RAYON_BOUTON),
        bgcolor=ACCENT, color=FOND, padding=PADDING_BOUTON, elevation=1)


def style_bouton_secondaire():
    """Action secondaire : surface discrète mais bien délimitée."""
    return ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=RAYON_BOUTON),
        bgcolor=PANEL_HAUT, color=TEXTE, padding=PADDING_BOUTON,
        side=ft.BorderSide(1, LIGNE), elevation=1)


def style_bouton_contour():
    """Action tertiaire : contour fin sur le fond des cartes."""
    return ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=RAYON_BOUTON),
        color=TEXTE, padding=PADDING_BOUTON,
        side=ft.BorderSide(1, LIGNE), elevation=0)


def style_bouton_texte():
    """Action de gestion compacte, alignée sur les autres boutons."""
    return ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=RAYON_BOUTON),
        color=ACCENT, padding=ft.Padding(12, 8))


def dégradé_entete():
    """Dégradé bleu nuit → accent, pour le bandeau de la fiche (docx)."""
    return ft.LinearGradient(
        colors=[hexc(BLEU_NUIT), hexc(BLEU)],
        begin=ft.Alignment(-1.0, -1.0), end=ft.Alignment(1.0, 1.0))


def dégradé_entete_app():
    """Dégradé sombre de l'en-tête de l'application (panneau Ziskbit)."""
    return ft.LinearGradient(
        colors=[hexc("#10121C"), hexc("#1A1430")],
        begin=ft.Alignment(-1.0, -1.0), end=ft.Alignment(1.0, 1.0))


def dégradé_bandeau():
    """Dégradé de référence partagé par les bandeaux des trois vues."""
    return ft.LinearGradient(
        colors=[hexc(c) for c in DEGRADE_BANDEAU],
        begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1))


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
    """Thème sombre de l'application, accent du panneau Ziskbit."""
    page.theme = ft.Theme(
        color_scheme_seed=ACCENT,
        font_family="Segoe UI",
    )
    page.dark_theme = ft.Theme(
        color_scheme_seed=ACCENT,
        font_family="Segoe UI",
    )
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = FOND
