# -*- coding: utf-8 -*-
"""Bandeaux visuels partagés par les vues de l'application.

Le bandeau Encyclo sert de référence : dégradé violet–bleu–turquoise, coins
arrondis et badges colorés. Les autres vues réutilisent le même composant,
sans multiplier les animations.
"""
import threading
import time

import flet as ft

from . import theme


_LOGOS = (
    (ft.Icons.PSYCHOLOGY, "#FF6C5CE7", "Cognition"),
    (ft.Icons.MENU_BOOK, "#FF00A8E8", "Cours"),
    (ft.Icons.LIGHTBULB, "#FFFFB020", "Idées"),
    (ft.Icons.SCHOOL, "#FF00C989", "UE"),
    (ft.Icons.PUBLIC, "#FFFF5C8A", "Sources"),
)

BADGES_FICHE = (
    (ft.Icons.DESCRIPTION_OUTLINED, "#FF6C5CE7", "Fiche"),
    (ft.Icons.AUTO_AWESOME, "#FFFFB020", "Extraction"),
    (ft.Icons.PRINT, "#FF00A8E8", "PDF"),
)

BADGES_UE = (
    (ft.Icons.SCHOOL, "#FF00C989", "UE"),
    (ft.Icons.MENU_BOOK, "#FF00A8E8", "Entrées"),
    (ft.Icons.ADD, "#FFFF5C8A", "Ressources"),
)


def _badge(icone, couleur, label, action=None, tooltip=None):
    return ft.Container(
        content=ft.Column([
            ft.Icon(icone, size=27, color="#FFFFFFFF"),
            ft.Text(label, size=9, color="#FFFFFFFF",
                    text_align=ft.TextAlign.CENTER, max_lines=1),
        ], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        width=110, height=72, alignment=ft.Alignment.CENTER,
        gradient=ft.LinearGradient(
            colors=[theme.hexc(couleur), theme.hexc("#FF7C8BFF")],
            begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1)),
        border_radius=18, padding=6,
        animate_scale=550, animate_rotation=550,
        on_click=action, tooltip=tooltip or label,
    )


def _animer_badges(page, badges):
    if not badges or not isinstance(page, ft.Page):
        return

    etat = {"pas": 0}

    def animer():
        while True:
            time.sleep(2.8)
            actif = etat["pas"] % len(badges)
            for i, badge in enumerate(badges):
                badge.scale = ft.Scale(1.12 if i == actif else 1.0)
                badge.rotate = ft.Rotate(
                    angle=0.08 if i == actif else 0.0)
            etat["pas"] += 1
            try:
                page.update()
            except Exception:
                return

    threading.Thread(target=animer, daemon=True).start()


def bandeau_section(titre, sous_titre, badges=_LOGOS, etiquette="",
                    page=None, animer=False, badges_en_tete=False,
                    actions=None, tooltips=None):
    """Retourne un bandeau homogène pour une vue de l'application."""
    actions = actions or {}
    tooltips = tooltips or {}
    controles_badges = [
        _badge(icone, couleur, label, action=actions.get(label),
               tooltip=tooltips.get(label))
        for icone, couleur, label in badges
    ]
    if animer:
        _animer_badges(page, controles_badges)

    colonne_titre = ft.Column([
        ft.Text(titre, size=22,
                weight=ft.FontWeight.BOLD, color="#FFFFFFFF"),
        ft.Text(sous_titre, size=12, color="#FFE4E9FF"),
    ], spacing=2)
    texte_etiquette = (
        ft.Text(etiquette, size=10, color="#FFD9DFFF",
                weight=ft.FontWeight.BOLD) if etiquette else ft.Container())
    if badges_en_tete and controles_badges:
        rangées = [ft.Row([
            colonne_titre,
            ft.Row(controles_badges, spacing=8, wrap=True, run_spacing=8),
            texte_etiquette,
        ], spacing=12, wrap=True,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN)]
    else:
        rangées = [
            ft.Row([
                colonne_titre,
                texte_etiquette,
            ], spacing=12, wrap=True,
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Row(controles_badges, spacing=10, wrap=True, run_spacing=8)
            if controles_badges else ft.Container(height=0),
        ]

    return ft.Container(
        content=ft.Column(
            rangées, spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        gradient=theme.dégradé_bandeau(),
        border_radius=20, padding=18,
        shadow=theme.OMBRE_CARTE_SOMBRE,
    )


def bandeau_encyclo(page=None, actions=None, tooltips=None):
    """Bandeau de référence de l'Encyclo, avec animation des badges."""
    return bandeau_section(
        "Encyclo psychologie",
        "Ton glossaire, tes UE et tes révisions au même endroit",
        badges=_LOGOS, etiquette="GLOSSAIRE  ·  QCM  ·  UE",
        page=page, animer=True, actions=actions, tooltips=tooltips)
