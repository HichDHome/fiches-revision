# -*- coding: utf-8 -*-
"""Personnalisation de l’application Flet : nom et icône.

Réplique de la section « Personnalisation » de l’ancienne interface
Tkinter : nom de l’application et boutons d’option d’icône avec vignettes.
Les choix sont stockés dans ``parametres.json`` via le module ``icones``.
"""
import os

import flet as ft

import icones
from . import theme


def _chemin_icone(cle):
    return os.path.join(icones.DOSSIER, "icones", f"{cle}.png")


def dialogue_personnalisation(page, sur_enregistrement=None):
    """Ouvre le dialogue « Personnalisation » (nom + boutons d’option d’icône).

    Chaque icône est un bouton d’option exclusif avec sa vignette ; la
    sélection se fait au clic et se répercute immédiatement à l’affichage.
    `sur_enregistrement` est appelé après l’enregistrement pour rafraîchir
    le titre de l’application.
    """
    cle_selection = {"cle": icones.cle_icone()}
    f_nom = ft.TextField(
        label="Nom de l’application", value=icones.nom_app(), expand=True)
    options = []

    def raffraichir_options():
        for option in options:
            selectionne = option["cle"] == cle_selection["cle"]
            option["icon"].icon = (
                ft.Icons.RADIO_BUTTON_CHECKED if selectionne
                else ft.Icons.RADIO_BUTTON_UNCHECKED)
            option["icon"].color = (theme.ACCENT if selectionne
                                    else theme.MUTED)
            option["container"].bgcolor = (
                theme.PANEL_HAUT if selectionne else theme.PANEL)
            option["container"].border = theme.bordure(
                1, theme.ACCENT if selectionne else theme.LIGNE)
        page.update()

    def choisir(cle):
        cle_selection["cle"] = cle
        raffraichir_options()

    for cle, libelle in icones.ICONES.items():
        selectionne = cle == cle_selection["cle"]
        icone_radio = ft.Icon(
            ft.Icons.RADIO_BUTTON_CHECKED if selectionne
            else ft.Icons.RADIO_BUTTON_UNCHECKED,
            size=20, color=theme.ACCENT if selectionne else theme.MUTED)
        container = ft.Container(
            content=ft.Row([
                icone_radio,
                ft.Image(src=_chemin_icone(cle), width=26, height=26),
                ft.Text(libelle, size=13),
            ], spacing=8, tight=True),
            bgcolor=theme.PANEL_HAUT if selectionne else theme.PANEL,
            border=theme.bordure(
                1, theme.ACCENT if selectionne else theme.LIGNE),
            border_radius=10, padding=ft.Padding(8, 6, 8, 6),
            on_click=lambda e, c=cle: choisir(c),
            tooltip=f"Choisir l’icône {libelle}",
        )
        options.append({"cle": cle, "container": container,
                        "icon": icone_radio})

    def enregistrer(_=None):
        icones.enregistrer(f_nom.value or "", cle_selection["cle"])
        page.pop_dialog()
        if sur_enregistrement:
            sur_enregistrement()
        page.update()

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Text("Personnalisation", size=18,
                      weight=ft.FontWeight.BOLD),
        content=ft.Column([
            f_nom,
            ft.Text("Icône :", size=13, color=theme.MUTED),
            ft.Column([o["container"] for o in options], spacing=6),
        ], spacing=12, width=520, scroll=ft.ScrollMode.AUTO),
        actions=[
            ft.TextButton("Annuler", on_click=lambda e: page.pop_dialog()),
            ft.FilledButton("Enregistrer", on_click=enregistrer),
        ])
    page.show_dialog(dlg)
    page.update()
    return dlg
