# -*- coding: utf-8 -*-
"""Dialogue Flet pour réviser le glossaire avec un QCM."""
import flet as ft

from . import theme


def ouvrir_qcm(page, glossaire, notifier):
    """Ouvre un QCM de 10 questions maximum depuis le glossaire."""
    from revision import QcmSession, generer_questions

    questions = generer_questions(glossaire, nombre=10)
    if not questions:
        notifier("Il faut au moins 4 définitions distinctes pour lancer un QCM.",
                 erreur=True)
        return None
    session = QcmSession(questions)

    lbl_progression = ft.Text(size=12, color=theme.MUTED)
    lbl_question = ft.Text(size=17, weight=ft.FontWeight.BOLD,
                           selectable=True)
    lbl_feedback = ft.Text(size=12, color=theme.MUTED, selectable=True)
    lbl_score = ft.Text(size=12, color=theme.ACCENT)
    zone_choix = ft.Column(spacing=6)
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
            lbl_progression.value = "QCM terminé"
            lbl_question.value = (
                f"Score final : {session.score}/{len(session.questions)}")
            lbl_feedback.value = "Tu peux fermer cette fenêtre et relire le glossaire."
            lbl_feedback.color = theme.MUTED
            zone_choix.controls = []
            btn_suivant.disabled = True
            return
        question = session.questions[session.index]
        lbl_progression.value = (
            f"Question {session.index + 1}/{len(session.questions)}")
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

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Text("QCM — révision du glossaire"),
        content=ft.Column([
            lbl_progression,
            lbl_question,
            lbl_score,
            zone_choix,
            lbl_feedback,
        ], spacing=10, scroll=ft.ScrollMode.AUTO, width=620, height=460),
        actions=[
            ft.TextButton("Fermer", on_click=lambda e: page.pop_dialog()),
            btn_suivant,
        ])
    page.show_dialog(dlg)
    afficher()
    page.update()
    return dlg
