# -*- coding: utf-8 -*-
"""Bandeaux visuels partagés par les vues de l'application.

Le bandeau Encyclo sert de référence : dégradé violet–bleu–turquoise, coins
arrondis et badges colorés. Les autres vues réutilisent le même composant.

Animation : les badges restent fixes ; seuls les pictos sont animés —
oscillation douce en continu avec phase décalée, survol quasi imperceptible
et tremblement au clic. L’espacement des badges est suffisant pour qu’ils ne
se touchent jamais, même en animation. Une coroutine unique par page anime
tous les bandeaux (Fiche, Encyclo, UE).
"""
import asyncio
import math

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
    (ft.Icons.PICTURE_AS_PDF, "#FF00A8E8", "PDF"),
    (ft.Icons.PRINT, "#FF00C989", "DOCX"),
    (ft.Icons.FOLDER_OPEN, "#FF7C8BFF", "Mes fiches"),
    (ft.Icons.SETTINGS, "#FFFF5C8A", "Réglages"),
    (ft.Icons.SAVE, "#FF3FBF8F", "Enregistrer"),
    (ft.Icons.AUTO_FIX_HIGH, "#FFFF9F43", "Compléter"),
    (ft.Icons.MANAGE_SEARCH, "#FF54A0FF", "Scanner"),
)

BADGES_UE = (
    (ft.Icons.SCHOOL, "#FF00C989", "UE"),
    (ft.Icons.MENU_BOOK, "#FF00A8E8", "Entrées"),
    (ft.Icons.ADD, "#FFFF5C8A", "Ressources"),
)


def _badge(icone, couleur, label, action=None, tooltip=None, anim=None,
           index=0):
    """Badge fixe dont le picto est animé ; `anim` partage l'état d'animation."""
    pict = ft.Icon(icone, size=27, color="#FFFFFFFF",
                   animate_scale=180, animate_rotation=120)
    entree = None
    if anim is not None:
        entree = {"icone": pict, "phase": index * 0.9, "clic_jusqu_a": 0.0}
        anim["entrees"].append(entree)

    def survol(e, pict=pict):
        if anim is None:
            return
        # Survol quasi imperceptible : seul le picto grandit légèrement.
        pict.scale = ft.Scale(1.06 if e.data == "true" else 1.0)
        anim["page"].update()

    def cliquer(e, action=action, entree=entree):
        if entree is not None:
            entree["clic_jusqu_a"] = anim["t"] + 0.55  # tremblement ~0,5 s
        if action:
            action(e)

    return ft.Container(
        content=ft.Column([
            pict,
            ft.Text(label, size=9, color="#FFFFFFFF",
                    text_align=ft.TextAlign.CENTER, max_lines=1),
        ], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        width=110, height=72, alignment=ft.Alignment.CENTER,
        gradient=ft.LinearGradient(
            colors=[theme.hexc(couleur), theme.hexc("#FF7C8BFF")],
            begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1)),
        border_radius=18, padding=6,
        on_hover=survol if anim is not None else None,
        on_click=cliquer, tooltip=tooltip or label,
    )


def _etat_animation(page):
    """État d’animation partagé par tous les bandeaux d’une même page."""
    etat = getattr(page, "_badges_anim", None)
    if etat is None:
        etat = {"t": 0.0, "page": page, "entrees": [], "lance": False}
        setattr(page, "_badges_anim", etat)
    return etat


def _lancer_animation_pictos(page, anim):
    """Anime les pictos sans jamais déplacer les badges.

    Oscillation douce en continu, tremblement amorti au clic. La coroutine
    s'arrête si la page se ferme.
    """
    async def boucle():
        try:
            while True:
                await asyncio.sleep(0.12)
                anim["t"] += 0.12
                for entree in anim["entrees"]:
                    if anim["t"] < entree["clic_jusqu_a"]:
                        reste = entree["clic_jusqu_a"] - anim["t"]
                        angle = (0.20 * math.sin(38 * anim["t"])
                                 * min(1.0, reste * 4))
                    else:
                        angle = 0.05 * math.sin(1.3 * anim["t"]
                                                + entree["phase"])
                    entree["icone"].rotate = ft.Rotate(angle=angle)
                page.update()
        except Exception:
            return

    page.run_task(boucle)


def bandeau_section(titre, sous_titre, badges=_LOGOS, etiquette="",
                    page=None, animer=False, badges_en_tete=False,
                    actions=None, tooltips=None):
    """Retourne un bandeau homogène pour une vue de l'application."""
    actions = actions or {}
    tooltips = tooltips or {}
    anim = None
    if animer and isinstance(page, ft.Page):
        anim = _etat_animation(page)
    controles_badges = [
        _badge(icone, couleur, label, action=actions.get(label),
               tooltip=tooltips.get(label), anim=anim, index=i)
        for i, (icone, couleur, label) in enumerate(badges)
    ]
    if anim is not None and anim["entrees"] and not anim["lance"]:
        anim["lance"] = True
        _lancer_animation_pictos(page, anim)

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
            ft.Row(controles_badges, spacing=12, wrap=True, run_spacing=10),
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
            ft.Row(controles_badges, spacing=14, wrap=True, run_spacing=10)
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
    """Bandeau de référence de l'Encyclo, avec pictos animés."""
    return bandeau_section(
        "Encyclo psychologie",
        "Ton glossaire, tes UE et tes révisions au même endroit",
        badges=_LOGOS, etiquette="GLOSSAIRE  ·  QCM  ·  UE",
        page=page, animer=True, actions=actions, tooltips=tooltips)
