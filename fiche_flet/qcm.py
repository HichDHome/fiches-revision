# -*- coding: utf-8 -*-
"""Dialogue Flet pour réviser le glossaire avec un QCM analysé."""
import flet as ft

from . import theme


def _cartes_analyse(analyse):
    """Construit le bilan lisible affiché à la fin d'un QCM."""
    cartes = [ft.Container(
        content=ft.Column([
            ft.Text(
                f"{analyse['correctes']}/{analyse['total']} bonnes réponses "
                f"({analyse['pourcentage']} %)",
                size=15, weight=ft.FontWeight.BOLD, color=theme.ACCENT),
            ft.Text(
                f"{analyse['erreurs']} erreur(s) à revoir"
                + (f" · {analyse['non_repondues']} non réponse(s)"
                   if analyse["non_repondues"] else ""),
                size=12, color=theme.MUTED),
        ], spacing=3),
        bgcolor=theme.PANEL_HAUT, border_radius=12, padding=12)]

    if len(analyse["par_ue"]) > 1:
        lignes_ue = []
        for nom_ue, stats in sorted(analyse["par_ue"].items()):
            lignes_ue.append(ft.Text(
                f"• {nom_ue} : {stats['correctes']}/{stats['total']} "
                f"({stats['repondues']} question(s) répondues)",
                size=11, color=theme.MUTED))
        cartes.append(ft.Container(
            content=ft.Column(lignes_ue, spacing=3),
            bgcolor=theme.PANEL_HAUT, border_radius=12, padding=10))

    for reponse in analyse["reponses"]:
        correct = reponse["correct"]
        lignes = [ft.Row([
            ft.Text(f"{reponse['index'] + 1}. {reponse['terme']}",
                    size=12, weight=ft.FontWeight.BOLD, expand=True),
            ft.Text("✓ Correct" if correct else "✗ À revoir",
                    size=11, color=theme.VERT if correct else theme.DANGER,
                    weight=ft.FontWeight.BOLD),
        ], spacing=8),
            ft.Text(f"UE : {reponse['ue']}", size=10, color=theme.MUTED)]
        if not correct:
            lignes.extend([
                ft.Text(f"Ta réponse : {reponse['choix']}", size=11,
                        color=theme.DANGER, selectable=True),
                ft.Text(f"Bonne réponse : {reponse['bonne_reponse']}",
                        size=11, color=theme.VERT, selectable=True),
            ])
        cartes.append(ft.Container(
            content=ft.Column(lignes, spacing=3),
            bgcolor=theme.PANEL_HAUT, border_radius=10,
            padding=ft.Padding(10, 7, 10, 7)))
    return cartes


def ouvrir_qcm(page, glossaire, notifier, ue=None):
    """Ouvre un QCM de 10 questions maximum, éventuellement limité à une UE.

    Les termes sont priorisés selon leur progression. Les réponses sont
    enregistrées une seule fois, à la fin de la session ou à la fermeture ;
    le bilan final indique le score, les erreurs et la répartition par UE.
    """
    from progression import enregistrer_session, ordre_priorite
    from revision import QcmSession, generer_questions

    ue_selection = (ue or "Toutes les UE").strip() or "Toutes les UE"
    questions = generer_questions(
        glossaire, nombre=10, ue=ue_selection,
        priorite=ordre_priorite(glossaire))
    if not questions:
        if ue_selection != "Toutes les UE":
            notifier(
                f"Il faut au moins 4 définitions distinctes dans l’UE "
                f"« {ue_selection} » pour lancer un QCM. Choisis une autre UE "
                "ou complète le glossaire.", erreur=True)
        else:
            notifier("Il faut au moins 4 définitions distinctes pour lancer "
                     "un QCM.", erreur=True)
        return None
    session = QcmSession(questions)
    progression_traitee = False

    def sauvegarder_progression():
        """Persiste les réponses une fois, même si on ferme tôt."""
        nonlocal progression_traitee
        if progression_traitee:
            return False
        progression_traitee = True
        if not session.reponses:
            return False
        try:
            enregistrer_session(session.reponses)
        except Exception as ex:
            notifier(f"Progression non enregistrée : {ex}", erreur=True)
            return False
        notifier("Progression du QCM enregistrée.")
        return True

    lbl_progression = ft.Text(size=12, color=theme.MUTED)
    lbl_question = ft.Text(size=17, weight=ft.FontWeight.BOLD,
                           selectable=True)
    lbl_feedback = ft.Text(size=12, color=theme.MUTED, selectable=True)
    lbl_score = ft.Text(size=12, color=theme.ACCENT)
    zone_choix = ft.Column(spacing=8)
    btn_suivant = ft.FilledButton("Suivant", on_click=lambda e: suivant())

    def repondre(choix):
        if session.repondu or session.termine:
            return
        question = session.questions[session.index]
        correct = session.repondre(choix)
        for tile in zone_choix.controls:
            tile.disabled = True
        lbl_feedback.value = (
            "Bonne réponse ✓" if correct else
            "Réponse incorrecte. Bonne réponse : " + question["bonne_reponse"])
        lbl_feedback.color = theme.VERT if correct else theme.DANGER
        lbl_score.value = f"Score : {session.score}/{len(session.questions)}"
        btn_suivant.disabled = False
        page.update()

    def suivant(_=None):
        if session.suivant():
            afficher()
            page.update()

    def afficher():
        if session.termine:
            analyse = session.analyse()
            progression_ok = sauvegarder_progression()
            lbl_progression.value = (
                "Analyse du QCM"
                + (" · progression enregistrée" if progression_ok else ""))
            lbl_question.value = (
                f"Score final : {session.score}/{len(session.questions)} "
                f"({analyse['pourcentage']} %)")
            lbl_score.value = (
                f"{analyse['erreurs']} erreur(s) · "
                f"{len(analyse['par_ue'])} UE")
            lbl_feedback.value = (
                "Bilan détaillé ci-dessous : relis les réponses marquées "
                "« À revoir »." if analyse["erreurs"] else
                "Excellent : toutes les réponses sont correctes !")
            lbl_feedback.color = (theme.DANGER if analyse["erreurs"]
                                  else theme.VERT)
            zone_choix.controls = _cartes_analyse(analyse)
            btn_suivant.disabled = True
            return
        question = session.questions[session.index]
        lbl_progression.value = (
            f"Question {session.index + 1}/{len(session.questions)}"
            + (f" · {question.get('ue', 'Général')}"
               if question.get("ue") else ""))
        lbl_question.value = question["terme"]
        lbl_feedback.value = "Choisis la définition correspondante."
        lbl_feedback.color = theme.MUTED
        lbl_score.value = f"Score : {session.score}/{len(session.questions)}"
        zone_choix.controls = [
            ft.ListTile(
                title=ft.Text(choix, size=12),
                on_click=lambda e, c=choix: repondre(c),
                bgcolor=theme.PANEL_HAUT)
            for choix in question["choix"]]
        btn_suivant.disabled = True

    def fermer(_=None):
        sauvegarder_progression()
        page.pop_dialog()

    titre_ue = "" if ue_selection == "Toutes les UE" else f" — {ue_selection}"
    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Text(f"QCM — révision du glossaire{titre_ue}"),
        content=ft.Column([
            lbl_progression,
            lbl_question,
            lbl_score,
            zone_choix,
            lbl_feedback,
        ], spacing=10, scroll=ft.ScrollMode.AUTO, width=680, height=500),
        actions=[
            ft.TextButton("Fermer", on_click=fermer),
            btn_suivant,
        ])
    page.show_dialog(dlg)
    afficher()
    page.update()
    return dlg
