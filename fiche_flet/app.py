# -*- coding: utf-8 -*-
"""
Fenêtre principale Flet du module Fiches — phase 1 de la refonte.

Layout : formulaire à gauche, APERÇU LIVE de la fiche à droite (fidèle
au .docx, même palette que generateur_docx.py).

Réutilise sans modification :
  lire_documents, analyser_cours, generateur_docx, memoire, parametres.
"""
import json
import os
import threading

import flet as ft

from . import apercu, theme

try:
    import parametres
except Exception:
    parametres = None


def _ues():
    try:
        return list(parametres.ues())
    except Exception:
        return ["Général"]


def generer_docx(data: dict, sortie: str) -> tuple[str, str]:
    """Génère le .docx (comme l'appli Tk : generateur_docx + mémoire).

    Retourne (chemin_final, messages_mémoire). Réessaie sous « (2).docx »
    si le fichier est ouvert dans Word. Lève une exception en dernier recours.
    """
    import io
    from contextlib import redirect_stdout
    try:
        import generateur_docx
        essai, n = sortie, 1
        while True:
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    generateur_docx.generate(data, essai, None)
                return essai, buf.getvalue().strip()
            except PermissionError:
                n += 1
                racine, ext = os.path.splitext(sortie)
                essai = f"{racine} ({n}){ext}"
    except PermissionError:
        raise
    except Exception as ex:
        raise RuntimeError(str(ex)) from ex


def _dossier_fiches():
    try:
        return parametres.dossier_fiches()
    except Exception:
        return os.getcwd()


def main(page: ft.Page):
    theme.appliquer_theme(page)
    page.title = "Fiches-Révision — aperçu live"
    page.padding = 0
    try:
        page.window.width = 1280
        page.window.height = 820
        page.window.min_width = 980
        page.window.min_height = 640
    except Exception:
        pass

    etat = {"data": {"titre": "", "sous_titre": "", "ue": "", "meta": {},
                     "recto": [], "verso": []},
            "chemin_json": None}

    # ------------------------------------------------------------ aperçu
    panneau_apercu = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO)

    def rafraichir(_=None):
        d = etat["data"]
        d["titre"] = f_titre.value or ""
        d["sous_titre"] = f_sous_titre.value or ""
        d["ue"] = f_ue.value or ""
        panneau_apercu.controls = [apercu.apercu_fiche(d)]
        page.update()

    def statut(msg: str, erreur: bool = False):
        page.open(ft.SnackBar(ft.Text(msg),
                              bgcolor=ft.Colors.RED_700 if erreur else None))

    # ---------------------------------------------------------- formulaire
    f_titre = ft.TextField(label="Titre", expand=True, on_change=rafraichir)
    f_sous_titre = ft.TextField(label="Sous-titre", expand=True,
                                on_change=rafraichir)
    f_ue = ft.Dropdown(label="UE",
                       options=[ft.dropdown.Option(u) for u in _ues()],
                       value=(_ues() or [None])[0], width=280,
                       on_select=rafraichir)

    # ouvrir une fiche JSON existante
    picker = ft.FilePicker()

    def charger_resultat(e):
        if not e.files:
            return
        chemin = e.files[0].path
        try:
            with open(chemin, encoding="utf-8") as f:
                d = json.load(f)
        except Exception as ex:
            statut(f"Lecture impossible : {ex}", erreur=True)
            return
        etat["data"] = d
        etat["chemin_json"] = chemin
        f_titre.value = d.get("titre", "")
        f_sous_titre.value = d.get("sous_titre", "")
        if d.get("ue"):
            f_ue.value = d["ue"]
        rafraichir()
        statut(f"Fiche chargée : {os.path.basename(chemin)}")

    picker.on_result = charger_resultat
    page.services.append(picker)

    def ouvrir_fiche(_=None):
        picker.pick_files(
            dialog_title="Ouvrir une fiche JSON",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["json"], allow_multiple=False)

    # enregistrer le JSON
    picker_save = ft.FilePicker()

    def sauver_resultat(e):
        if not e.file:
            return
        chemin = e.file.path
        if not chemin.endswith(".json"):
            chemin += ".json"
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(etat["data"], f, ensure_ascii=False, indent=2)
        etat["chemin_json"] = chemin
        statut(f"Fiche enregistrée : {os.path.basename(chemin)}")

    picker_save.on_result = sauver_resultat
    page.services.append(picker_save)

    def enregistrer_json(_=None):
        rafraichir()
        base = os.path.basename(etat["chemin_json"] or "ma_fiche.json")
        picker_save.save_file(dialog_title="Enregistrer la fiche (JSON)",
                              file_name=base)

    # générer le .docx (réutilise generateur_docx + memoire, comme l'appli Tk)
    def generer_travail(sortie):
        try:
            essai, messages = generer_docx(etat["data"], sortie)
            page.open(ft.SnackBar(ft.Text(
                f"Fiche générée : {os.path.basename(essai)}"
                + (f" — {messages}" if messages else ""))))
        except Exception as ex:
            page.open(ft.SnackBar(ft.Text(f"Erreur de génération : {ex}"),
                                  bgcolor=ft.Colors.RED_700))
        page.update()

    def generer(_=None):
        rafraichir()
        base = os.path.basename(etat["chemin_json"] or "ma_fiche").rsplit(".", 1)[0]
        sortie = os.path.join(_dossier_fiches(), base + ".docx")
        threading.Thread(target=generer_travail, args=(sortie,),
                         daemon=True).start()

    boutons = ft.Row([
        ft.FilledButton("Ouvrir une fiche…", icon=ft.Icons.FOLDER_OPEN,
                        on_click=ouvrir_fiche),
        ft.OutlinedButton("Enregistrer (JSON)", icon=ft.Icons.SAVE,
                          on_click=enregistrer_json),
        ft.FilledTonalButton("Générer le .docx", icon=ft.Icons.PRINT,
                             on_click=generer),
    ], spacing=8, wrap=True, run_spacing=8)

    carte_form = ft.Container(
        content=ft.Column([
            ft.Text("Fiche", size=18, weight=ft.FontWeight.BOLD),
            f_titre, f_sous_titre, f_ue,
            ft.Divider(),
            ft.Text("Bientôt ici : documents de cours, extraction, sections "
                    "éditables (phase 1 en cours).", size=12,
                    color=theme.GRIS_TEXTE),
            boutons,
        ], spacing=12, scroll=ft.ScrollMode.AUTO),
        width=380, bgcolor=theme.CARTE, border_radius=12, padding=18,
        shadow=ft.BoxShadow(blur_radius=8, color="#1A000000",
                            offset=ft.Offset(0, 2)))

    # ------------------------------------------------------------ layout
    def basculer_theme(_=None):
        page.theme_mode = (ft.ThemeMode.DARK if
                           page.theme_mode == ft.ThemeMode.LIGHT
                           else ft.ThemeMode.LIGHT)
        page.bgcolor = None
        page.update()

    page.appbar = ft.AppBar(
        title=ft.Text("Fiches-Révision", weight=ft.FontWeight.BOLD),
        bgcolor=ft.Colors.SURFACE,
        actions=[ft.IconButton(icon=ft.Icons.DARK_MODE,
                               tooltip="Thème sombre / clair",
                               on_click=basculer_theme)])

    page.add(
        ft.Container(
            content=ft.Row([
                carte_form,
                ft.VerticalDivider(width=1),
                ft.Container(content=ft.Column([
                    ft.Text("Aperçu (rendu Word, en temps réel)", size=12,
                            color=theme.GRIS_TEXTE),
                    panneau_apercu,
                ], spacing=6, expand=True),
                    expand=True, min_width=480),
            ], spacing=14, expand=True,
               vertical_alignment=ft.CrossAxisAlignment.START),
            padding=14, expand=True,
        ),
    )
    rafraichir()
