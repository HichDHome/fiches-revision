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


def ouvrir_qcm(page, glossaire, notifier, ue=None, nombre=10,
               a_revoir_seulement=False):
    """Ouvre un QCM de `nombre` questions maximum, éventuellement limité à une
    UE et/ou aux notions « à revoir ».

    Les termes sont priorisés selon leur progression. **Chaque réponse est
    persistée immédiatement** dans `progression.json` : aucune réponse n'est
    perdue, même si la fenêtre est fermée en cours de session. Un résumé de
    session est tracé dans l'historique à la fin ou à la fermeture. Le bilan
    final indique le score, les erreurs et la répartition par UE.
    """
    from progression import (enregistrer_reponse, enregistrer_session_resume,
                             ordre_priorite)
    from revision import QcmSession, generer_questions

    ue_selection = (ue or "Toutes les UE").strip() or "Toutes les UE"
    nombre = max(4, int(nombre or 10))
    priorite = ordre_priorite(glossaire)
    questions = generer_questions(
        glossaire, nombre=nombre, ue=ue_selection, priorite=priorite,
        a_revoir_seulement=a_revoir_seulement)
    if not questions:
        if a_revoir_seulement:
            notifier("Aucune notion « à revoir » disponible pour ce QCM. "
                     "Fais d'abord un QCM classique ou complète le glossaire.",
                     erreur=True)
        elif ue_selection != "Toutes les UE":
            notifier(
                f"Il faut au moins 4 définitions distinctes dans l’UE "
                f"« {ue_selection} » pour lancer un QCM. Choisis une autre UE "
                "ou complète le glossaire.", erreur=True)
        else:
            notifier("Il faut au moins 4 définitions distinctes pour lancer "
                     "un QCM.", erreur=True)
        return None
    session = QcmSession(questions)
    session_tracee = False

    def tracer_session():
        """Trace le résumé de session dans l'historique, une seule fois."""
        nonlocal session_tracee
        if session_tracee or not session.reponses:
            return
        session_tracee = True
        try:
            enregistrer_session_resume(session.reponses, ue=ue_selection)
        except Exception:
            pass       # l'historique est un appoint, jamais un bloqueur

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
        # Persiste la réponse immédiatement : même si la fenêtre est fermée
        # en cours de session, la progression n'est jamais perdue.
        try:
            enregistrer_reponse(question["terme"],
                                question.get("ue") or "Général",
                                correct=bool(correct))
        except Exception as ex:
            notifier(f"Progression non enregistrée : {ex}", erreur=True)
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
            tracer_session()
            lbl_progression.value = "Analyse du QCM · progression enregistrée"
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
        # Les réponses sont déjà persistées une par une dans `repondre()` ;
        # on trace juste le résumé de session pour l'historique.
        tracer_session()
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
