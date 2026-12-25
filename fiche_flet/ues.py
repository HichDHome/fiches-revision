# -*- coding: utf-8 -*-
"""
Vue « UE » de l'interface Flet — l'Éditeur UE :
  - unités d'enseignement : ajouter / sélectionner / supprimer
  - entrées de l'UE : reclasser vers une autre UE, supprimer
  - injection manuelle d'une ressource (définition, concept, auteur),
    avec préremplissage Wikipédia du détail

Réutilise memoire.py (par_ue, injecter_ressource, definir_ue,
supprimer_entree) et parametres.py (UES) — aucune logique dupliquée.
"""
import threading

import flet as ft

from . import logos, theme

TYPES = [("definition", "Définition"), ("concept", "Concept"),
         ("auteur", "Auteur")]


def construire(page, get_ue_courante, notifier, sur_changement=None):
    """Retourne (contrôle de la vue, fonction de rafraîchissement).

    get_ue_courante : UE active dans l'onglet Fiche (défaut d'injection).
    sur_changement : appelé après toute modification de la mémoire.
    """
    etat = {"ue": None}

    def ues():
        try:
            import parametres
            return list(parametres.ues())
        except Exception:
            return ["Général"]

    # ---------------------------------------------------- liste des UE
    liste_ues = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)
    f_nouvelle_ue = ft.TextField(label="Nouvelle UE", expand=True)

    def selecteur_ue(nom):
        etat["ue"] = nom
        maj_ues()
        maj_entrees()

    def maj_ues():
        try:
            import memoire
            rep = memoire.par_ue()
        except Exception:
            rep = {}
        if etat["ue"] not in ues():
            etat["ue"] = ues()[0] if ues() else "Général"
        cartes = []
        for nom in ues():
            n = sum(len(v) for v in rep.get(nom, {}).values())
            actif = nom == etat["ue"]
            cartes.append(ft.Container(
                content=ft.Row([
                    ft.Text(nom, size=13, expand=True,
                            weight=ft.FontWeight.BOLD if actif else
                            ft.FontWeight.NORMAL,
                            color=theme.hexc(theme.ACCENT) if actif
                            else None),
                    ft.Text(f"{n} entrée(s)", size=11,
                            color=theme.MUTED),
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINED, icon_size=18,
                        icon_color=theme.MUTED,
                        tooltip="Supprimer cette UE",
                        on_click=lambda e, n_nom=nom: supprimer_ue(n_nom)),
                ], spacing=4),
                bgcolor=("#FF353B63" if actif else theme.PANEL_HAUT),
                border=theme.bordure(
                    1, theme.ACCENT if actif else theme.LIGNE),
                border_radius=12, padding=ft.Padding(8, 4, 8, 4),
                on_click=lambda e, n_nom=nom: selecteur_ue(n_nom)))
        liste_ues.controls = cartes

    def ajouter_ue(_=None):
        nom = (f_nouvelle_ue.value or "").strip()
        if not nom:
            return
        try:
            import parametres
            parametres.ajouter_ue(nom)
            f_nouvelle_ue.value = ""
            etat["ue"] = nom
            maj_ues()
            maj_entrees()
            notifier(f"UE « {nom} » créée.")
            if sur_changement:
                sur_changement()
        except Exception as ex:
            notifier(str(ex), erreur=True)

    def supprimer_ue(nom):
        if nom == "Général":
            notifier("L'UE « Général » ne peut pas être supprimée.",
                     erreur=True)
            return
        try:
            import parametres
            parametres.supprimer_ue(nom)
            if etat["ue"] == nom:
                etat["ue"] = None
            maj_ues()
            maj_entrees()
            notifier(f"UE « {nom} » supprimée (ses entrées restent dans "
                     "la mémoire, reclassables).")
            if sur_changement:
                sur_changement()
        except Exception as ex:
            notifier(str(ex), erreur=True)

    liste_progressions = ft.Column(spacing=6)
    liste_historique = ft.Column(spacing=4)
    f_filtre_prog_ue = ft.Dropdown(
        label="Filtrer UE", value="Toutes les UE", width=220, text_size=12,
        options=[ft.dropdown.Option("Toutes les UE")])
    f_filtre_prog_statut = ft.Dropdown(
        label="Filtrer statut", value="Tous", width=160, text_size=12,
        options=[ft.dropdown.Option(v) for v in
                 ("Tous", "Acquis", "À revoir", "En cours", "Non vu")])
    # Flet 1.1.4 : on_change s'assigne après la création du Dropdown
    f_filtre_prog_ue.on_change = lambda e: maj_progressions()
    f_filtre_prog_statut.on_change = lambda e: maj_progressions()

    def _confirmer_reinit_ue(nom_ue):
        import progression
        page.pop_dialog()
        n = progression.reinitialiser_ue(nom_ue)
        notifier(f"Progression réinitialisée pour « {nom_ue} » "
                 f"({n} terme(s) effacé(s)).")
        maj_progressions()
        if sur_changement:
            sur_changement()

    def _demander_reinit_ue(nom_ue):
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Réinitialiser « {nom_ue} » ?"),
            content=ft.Text(
                "Les statuts et scores de progression de cette UE seront "
                "effacés (le glossaire lui-même est conservé).", width=420),
            actions=[
                ft.TextButton("Annuler", on_click=lambda e: page.pop_dialog()),
                ft.FilledButton(
                    "Réinitialiser",
                    on_click=lambda e: _confirmer_reinit_ue(nom_ue))])
        page.show_dialog(dlg)

    def maj_progressions():
        """Panneau « Mes progressions » : résumés par UE avec filtres, détail
        par statut, réinitialisation et historique des sessions QCM."""
        import memoire
        import progression
        try:
            glossaire = memoire.charger().get("glossaire", {})
            resumes = progression.resumes_ues(glossaire)
            data = progression.charger()
        except Exception:
            glossaire, resumes = {}, {}
            data = {"termes": {}, "sessions": []}

        # met à jour les options du filtre UE
        ues = sorted(resumes, key=str.casefold)
        choices = ["Toutes les UE"] + ues
        f_filtre_prog_ue.options = [ft.dropdown.Option(c) for c in choices]
        if f_filtre_prog_ue.value not in choices:
            f_filtre_prog_ue.value = "Toutes les UE"
        filtre_ue = f_filtre_prog_ue.value
        filtre_statut = f_filtre_prog_statut.value

        cartes = []
        if filtre_statut == "Tous":
            for nom_ue, res in sorted(resumes.items(),
                                      key=lambda kv: kv[0].casefold()):
                if filtre_ue != "Toutes les UE" and nom_ue != filtre_ue:
                    continue
                cartes.append(ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Text(nom_ue, size=12, weight=ft.FontWeight.BOLD,
                                    expand=True),
                            ft.Text(f"{res['pourcentage']} %", size=11,
                                    color=theme.ACCENT),
                            ft.IconButton(
                                icon=ft.Icons.RESTART_ALT, icon_size=16,
                                tooltip=f"Réinitialiser la progression de "
                                        f"« {nom_ue} »",
                                on_click=lambda e, u=nom_ue:
                                _demander_reinit_ue(u)),
                        ], spacing=4),
                        ft.ProgressBar(
                            value=(res["pourcentage"] / 100)
                            if res["total"] else 0, height=6),
                        ft.Text(
                            f"{res['acquis']} acquise(s) · "
                            f"{res['a_revoir']} à parfaire"
                            + (f" · {res['en_cours']} en cours"
                               if res["en_cours"] else "")
                            + f" · {res['total']} au total",
                            size=10, color=theme.MUTED),
                    ], spacing=3),
                    bgcolor=theme.PANEL_HAUT, border_radius=10,
                    padding=ft.Padding(8, 6, 8, 6)))
        else:
            # détail des termes portant le statut choisi
            statut_cible = {"Acquis": "acquis", "À revoir": "a_revoir",
                            "En cours": "en_cours",
                            "Non vu": "non_vu"}[filtre_statut]
            for nom_ue in sorted(resumes, key=str.casefold):
                if filtre_ue != "Toutes les UE" and nom_ue != filtre_ue:
                    continue
                resume = progression.resume_par_ue(glossaire, data,
                                                   ue=nom_ue)
                for e in resume["entrees"]:
                    if e["statut"] != statut_cible:
                        continue
                    cartes.append(ft.Container(
                        content=ft.Row([
                            ft.Text(e["terme"], size=12, expand=True),
                            ft.Text(e["ue"], size=10, color=theme.MUTED),
                            ft.Text(f"{e['correctes']}✓/{e['erreurs']}✗",
                                    size=10, color=theme.MUTED),
                        ], spacing=8),
                        bgcolor=theme.PANEL_HAUT, border_radius=10,
                        padding=ft.Padding(8, 6, 8, 6)))
        liste_progressions.controls = cartes or [ft.Text(
            "Aucune progression pour l’instant : lance un QCM pour suivre "
            "tes notions (acquises vs à parfaire).",
            size=11, color=theme.MUTED)]

        # historique des sessions QCM (plus récentes d'abord)
        sessions = progression.historique_sessions(data, limite=8)
        liste_historique.controls = [
            ft.Text(f"{s['date']} · {s['ue']} : {s['correctes']}/{s['total']} "
                    f"({s['pourcentage']} %)", size=11, color=theme.MUTED)
            for s in sessions
        ] or [ft.Text("Aucune session QCM enregistrée.", size=11,
                      color=theme.MUTED)]

    carte_ues = ft.Container(
        content=ft.Column([
            ft.Text("Unités d'enseignement", size=15,
                    weight=ft.FontWeight.BOLD),
            ft.Row([f_nouvelle_ue,
                    ft.FilledButton("Ajouter", icon=ft.Icons.ADD,
                                    style=theme.style_bouton_secondaire(),
                                    on_click=ajouter_ue)]),
            ft.Container(height=1, bgcolor=theme.hexc(theme.LIGNE)),
            liste_ues,
            ft.Container(height=1, bgcolor=theme.hexc(theme.LIGNE)),
            ft.Text("Mes progressions", size=13, weight=ft.FontWeight.BOLD),
            ft.Row([f_filtre_prog_ue, f_filtre_prog_statut], spacing=8,
                   wrap=True, run_spacing=6),
            liste_progressions,
            ft.Text("Historique QCM", size=12, weight=ft.FontWeight.BOLD),
            liste_historique,
        ], spacing=10, expand=True),
        bgcolor=theme.PANEL, border_radius=theme.RAYON_CARTE,
        border=theme.bordure(1, theme.LIGNE),
        padding=18, min_height=theme.HAUTEUR_MIN_CARTE,
        shadow=theme.OMBRE_CARTE_SOMBRE)

    # ---------------------------------------------------- entrées de l'UE
    f_type = ft.Dropdown(
        value="definition",
        options=[ft.dropdown.Option(v, l) for v, l in TYPES], width=210)
    f_terme = ft.TextField(label="Terme / nom", expand=True)
    f_detail = ft.TextField(label="Détail / définition / apport",
                            expand=True, multiline=True, min_lines=2,
                            height=70)
    liste_entrees = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO,
                              expand=True)
    lbl_ue_entrees = ft.Text("", size=16, weight=ft.FontWeight.BOLD)

    def carte_entree(cle, nom, type_r, detail, occurrences=None, ue=None):
        """Une entrée avec reclassement (dropdown d'UE) et suppression."""
        cible = ft.Dropdown(
            value=ue,
            options=[ft.dropdown.Option(u) for u in ues()], width=190,
            on_select=lambda e: reclasser(cle, type_r, e.control.value))
        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Text(nom, size=13, weight=ft.FontWeight.BOLD),
                    cible,
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINED, icon_size=18,
                        icon_color=theme.MUTED,
                        tooltip="Supprimer l'entrée",
                        on_click=lambda e: supprimer(cle, type_r)),
                ], spacing=6, wrap=True, run_spacing=6),
                ft.Text(detail or "(sans détail)", size=12,
                        color=theme.MUTED if not detail else None,
                        selectable=True),
                *([ft.Text(f"×{occurrences}", size=10,
                           color=theme.hexc(theme.VERT))]
                  if occurrences and occurrences > 1 else []),
            ], spacing=3),
            bgcolor=theme.PANEL_HAUT, border_radius=12,
            padding=ft.Padding(12, 8, 12, 8))

    def reclasser(cle, type_r, nouvelle_ue):
        try:
            import memoire
            if memoire.definir_ue(cle, nouvelle_ue, type_r):
                try:
                    from apprentissage import enregistrer_ue
                    enregistrer_ue(cle, nouvelle_ue, type_r)
                except Exception:
                    pass
                notifier(f"« {cle} » reclassé dans « {nouvelle_ue} ».")
                maj_ues()
                maj_entrees()
                if sur_changement:
                    sur_changement()
            else:
                notifier("Entrée introuvable.", erreur=True)
        except Exception as ex:
            notifier(str(ex), erreur=True)

    def supprimer(cle, type_r):
        try:
            import memoire
            if memoire.supprimer_entree(cle, type_r):
                notifier(f"« {cle} » supprimé de la mémoire.")
                maj_ues()
                maj_entrees()
                if sur_changement:
                    sur_changement()
            else:
                notifier("Entrée introuvable.", erreur=True)
        except Exception as ex:
            notifier(str(ex), erreur=True)

    def maj_entrees():
        ue = etat["ue"] or "Général"
        lbl_ue_entrees.value = f"Entrées — {ue}"
        try:
            import memoire
            rep = memoire.par_ue().get(ue, {})
        except Exception:
            rep = {}
        cartes = []
        for e in rep.get("definitions", []):
            cartes.append(carte_entree(
                e["terme"].lower(), e["terme"], e.get("type", "definition"),
                e.get("definition", ""), e.get("occurrences"), ue))
        for e in rep.get("concepts", []):
            cartes.append(carte_entree(
                e["terme"].lower(), e["terme"], "concept",
                e.get("definition", ""), e.get("occurrences"), ue))
        for e in rep.get("auteurs", []):
            cartes.append(carte_entree(
                e["nom"].lower(), e["nom"], "auteur",
                e.get("contribution", ""), None, ue))
        liste_entrees.controls = cartes or [ft.Text(
            "Aucune entrée dans cette UE. Injecte une ressource ci-dessus "
            "ou génère des fiches.", size=12, color=theme.MUTED)]

    # ---------------------------------------------------- injection
    def injecter(_=None):
        type_r = f_type.value or "definition"
        terme = (f_terme.value or "").strip()
        detail = (f_detail.value or "").strip()
        if not terme:
            notifier("Donne un terme ou un nom.", erreur=True)
            return
        try:
            import memoire
            ue = etat["ue"] or get_ue_courante() or "Général"
            statut, message = memoire.injecter_ressource(
                ue, type_r, terme, detail)
            notifier(message, erreur=(statut == "invalide"))
            f_terme.value = ""
            f_detail.value = ""
            maj_ues()
            maj_entrees()
            if sur_changement:
                sur_changement()
        except Exception as ex:
            notifier(str(ex), erreur=True)

    def preremplir_wiki(_=None):
        terme = (f_terme.value or "").strip()
        if not terme:
            notifier("Donne d'abord un terme à préremplir.", erreur=True)
            return
        lbl_prempl.value = f"Recherche Wikipédia de « {terme} »…"
        lbl_prempl.visible = True
        page.update()

        def travail():
            try:
                import apprendre_wiki
                _titre, extrait = apprendre_wiki.resume_wikipedia(terme)
                f_detail.value = " ".join(extrait.split())[:400]
                lbl_prempl.value = "Détail prérempli — vérifie puis injecte."
            except Exception as ex:
                lbl_prempl.value = f"Wikipédia indisponible : {ex}"
            page.update()
        threading.Thread(target=travail, daemon=True).start()

    lbl_prempl = ft.Text("", size=11, color=theme.MUTED, visible=False,
                         expand=True)

    carte_entrees = ft.Container(
        content=ft.Column([
            lbl_ue_entrees,
            ft.Container(
                content=ft.Column([
                    ft.Text("Injecter une ressource", size=13,
                            weight=ft.FontWeight.BOLD),
                    ft.Row([f_type, f_terme],
                           spacing=8),
                    f_detail,
                    ft.Row([
                        ft.FilledButton(
                            "Injecter", icon=ft.Icons.ADD,
                            style=theme.style_bouton_primaire(),
                            on_click=injecter),
                        ft.OutlinedButton(
                            "Préremplir depuis Wikipédia", icon=ft.Icons.PUBLIC,
                            style=theme.style_bouton_contour(),
                            on_click=preremplir_wiki),
                    ], spacing=8, wrap=True, run_spacing=8),
                    lbl_prempl,
                ], spacing=6),
                bgcolor=theme.PANEL_HAUT,
                border=theme.bordure(1, theme.LIGNE),
                border_radius=14, padding=12),
            ft.Container(height=1, bgcolor=theme.hexc(theme.LIGNE)),
            liste_entrees,
        ], spacing=10, expand=True),
        bgcolor=theme.PANEL, border_radius=theme.RAYON_CARTE,
        border=theme.bordure(1, theme.LIGNE),
        padding=18, min_height=theme.HAUTEUR_MIN_CARTE,
        shadow=theme.OMBRE_CARTE_SOMBRE, expand=True)

    def rafraichir():
        maj_ues()
        maj_entrees()
        maj_progressions()
        page.update()

    rafraichir()
    grille = ft.ResponsiveRow([
        ft.Container(content=carte_ues, col={"xs": 10, "md": 10, "lg": 4}),
        ft.Container(content=carte_entrees, col={"xs": 10, "md": 10, "lg": 6}),
    ], columns=10, spacing=theme.ESPACEMENT_GRILLE,
       run_spacing=theme.ESPACEMENT_GRILLE, expand=True,
       vertical_alignment=ft.CrossAxisAlignment.START)
    def badge_ue(_=None):
        noms = ues()
        if not noms:
            return
        try:
            index = noms.index(etat["ue"])
        except ValueError:
            index = -1
        selecteur_ue(noms[(index + 1) % len(noms)])
        notifier(f"UE active : {etat['ue']}")
        page.update()

    def badge_entrees(_=None):
        liste_entrees.scroll_to(0)
        page.update()

    def badge_ressources(_=None):
        page.run_task(f_terme.focus)
        page.update()

    vue = ft.Column([
        logos.bandeau_section(
            "Unités d’enseignement",
            "Organise tes notions, définitions et ressources par UE",
            badges=logos.BADGES_UE, etiquette="", badges_en_tete=True,
            page=page, animer=True,
            actions={"UE": badge_ue, "Entrées": badge_entrees,
                     "Ressources": badge_ressources},
            tooltips={
                "UE": "Passer à l’UE suivante",
                "Entrées": "Revenir en haut des entrées de l’UE",
                "Ressources": "Saisir une nouvelle ressource",
            }),
        grille,
    ], spacing=theme.ESPACEMENT_GRILLE, expand=True,
       horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    return vue, rafraichir
