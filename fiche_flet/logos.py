# -*- coding: utf-8 -*-
"""Bandeau visuel de l'Encyclo : icônes vectorielles colorées et animation.

Les icônes Material sont vectorielles (nettes en HD) et les badges utilisent
 des dégradés. L'animation est désactivée pour les pages factices des tests
headless ; dans l'application réelle, une pulsation discrète est lancée dans
un thread daemon, comme les autres rafraîchissements Flet de l'application.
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


def _badge(icone, couleur, label):
    return ft.Container(
        content=ft.Column([
            ft.Icon(icone, size=27, color="#FFFFFFFF"),
            ft.Text(label, size=9, color="#FFFFFFFF",
                    text_align=ft.TextAlign.CENTER),
        ], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        width=66, height=66, alignment=ft.Alignment.CENTER,
        gradient=ft.LinearGradient(
            colors=[theme.hexc(couleur), theme.hexc("#FF7C8BFF")],
            begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1)),
        border_radius=20, padding=6,
        animate_scale=550, animate_rotation=550,
        tooltip=label,
    )


def bandeau_encyclo(page=None):
    """Retourne le bandeau coloré ; anime les badges sur une vraie page Flet."""
    badges = [_badge(icone, couleur, label)
              for icone, couleur, label in _LOGOS]

    if isinstance(page, ft.Page):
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

    return ft.Container(
        content=ft.Column([
            ft.Row([
                ft.Column([
                    ft.Text("Encyclo psychologie", size=22,
                            weight=ft.FontWeight.BOLD, color="#FFFFFFFF"),
                    ft.Text("Ton glossaire, tes UE et tes révisions au même endroit",
                            size=12, color="#FFE4E9FF"),
                ], spacing=2, expand=True),
                ft.Text("GLOSSAIRE  ·  QCM  ·  UE", size=10,
                        color="#FFD9DFFF", weight=ft.FontWeight.BOLD),
            ], spacing=12, wrap=True),
            ft.Row(badges, spacing=10, wrap=True, run_spacing=8),
        ], spacing=12),
        gradient=ft.LinearGradient(
            colors=[theme.hexc("#493D9E"), theme.hexc("#276FB9"),
                    theme.hexc("#168C8C")],
            begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1)),
        border_radius=20, padding=18,
        shadow=theme.OMBRE_CARTE_SOMBRE,
    )
