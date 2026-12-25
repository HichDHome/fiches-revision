# -*- coding: utf-8 -*-
"""Vue « Encyclo » : recherche, glossaire, QCM et nettoyage guidé."""
import os
import re
import threading

import flet as ft

from . import logos
from . import theme


def agreger_resultats_recherche(res):
    """Aplati les résultats par source en ajoutant le nom de la source.

    `res` est le dict `{source: [items]}` retourné par `recherche.chercher`.
    Retourne une liste d’items avec le champ `source` renseigné.
    """
    items = []
    for nom_source, resultats_source in res.items():
        for it in resultats_source:
            item = dict(it)
            item["source"] = nom_source
            items.append(item)
    return items


def _paragraphes(texte):
    """Découpe un article en paragraphes aérés à afficher."""
    blocs = [b.strip() for b in re.split(r"\n\s*\n", texte) if b.strip()]
    if len(blocs) == 1 and len(blocs[0]) > 1200 and "\n" in blocs[0]:
        blocs = [l.strip() for l in blocs[0].split("\n") if l.strip()]
    return blocs


def _texte_avec_liens(texte, glossaire, naviguer):
    """TextSpan d’un paragraphe, avec les termes du glossaire cliquables."""
    import glossaire_enrichir
    termes = [(c, (e.get("terme") or ""))
              for c, e in (glossaire or {}).items()]
    occurrences = glossaire_enrichir.occurrences_termes(texte, termes)
    spans = []
    position = 0
    for debut, fin, _, cle in occurrences:
        if debut > position:
            spans.append(ft.TextSpan(text=texte[position:debut]))
        if naviguer:
            spans.append(ft.TextSpan(
                text=texte[debut:fin],
                style=ft.TextStyle(color=theme.ACCENT,
                                   decoration=ft.TextDecoration.UNDERLINE),
                on_click=lambda e, c=cle: naviguer(c)))
        else:
            spans.append(ft.TextSpan(text=texte[debut:fin]))
        position = fin
    if position < len(texte):
        spans.append(ft.TextSpan(text=texte[position:]))
    return spans or [ft.TextSpan(text=texte)]


def dialogue_article(page, cle, entree, ouvrir_url=None, generer=None,
                     naviguer=None, glossaire=None):
    """Construit le dialogue « article complet » d’une entrée du glossaire.

    Mise en page aérée : galerie d’images locales, sommaire des entrées
    liées et mentions de termes du glossaire cliquables dans le texte.
    `naviguer(cle)` ouvre une autre entrée ; `ouvrir_url` et `generer` sont
    les callbacks des actions du dialogue.
    """
    import memoire
    if glossaire is None:
        glossaire = memoire.charger().get("glossaire", {})
    terme = entree.get("terme") or cle
    article = entree.get("article") or ""
    url = entree.get("article_url") or ""

    contenu = []
    # Galerie d’images stockées en local (jusqu’à trois visuels).
    noms = list(entree.get("article_images") or [])
    if not noms and entree.get("article_image"):
        noms = [entree["article_image"]]
    try:
        import glossaire_enrichir
        chemins = [glossaire_enrichir.chemin_image(n) for n in noms]
    except Exception:
        chemins = []
    images = [ft.Image(src=c, width=190, height=150, fit=ft.BoxFit.COVER,
                       border_radius=10)
              for c in chemins if c and os.path.exists(c)]
    if images:
        contenu.append(ft.Row(images, spacing=10))

    # Sommaire des entrées liées détectées dans le texte de l’article.
    if article and naviguer:
        liees = [(c, t) for c, t in
                 glossaire_enrichir.entrees_liees(article, glossaire)
                 if c != cle]
        if liees:
            contenu.append(ft.Column([
                ft.Text("Sommaire — entrées liées", size=12,
                        weight=ft.FontWeight.BOLD, color=theme.MUTED),
                ft.Row([ft.TextButton(
                    t, icon=ft.Icons.LINK,
                    on_click=lambda e, c=c: naviguer(c))
                    for c, t in liees], wrap=True, spacing=4, run_spacing=4),
            ], spacing=6))

    # Texte en paragraphes aérés, mentions de termes cliquables.
    for paragraphe in _paragraphes(article) if article else []:
        contenu.append(ft.Text(
            spans=_texte_avec_liens(paragraphe, glossaire, naviguer),
            size=15, color=theme.TEXTE))
    if not article:
        texte = (entree.get("definition_concise") or ""
                 or entree.get("definition") or "")
        contenu.append(ft.Text(
            texte or "Aucun contenu pour cette entrée.",
            size=15, selectable=True, color=theme.MUTED))

    actions = []
    if not article and generer:
        actions.append(ft.TextButton(
            "Générer l’article illustré", icon=ft.Icons.AUTO_AWESOME,
            on_click=lambda e: generer()))
    if url and ouvrir_url:
        actions.append(ft.TextButton(
            "Ouvrir sur Wikipédia", icon=ft.Icons.OPEN_IN_NEW,
            on_click=lambda e: ouvrir_url(url)))
    actions.append(ft.TextButton(
        "Fermer", on_click=lambda e: page.pop_dialog()))
    return ft.AlertDialog(
        modal=True,
        title=ft.Text(terme, size=20, weight=ft.FontWeight.BOLD),
        content=ft.Column(contenu, spacing=16, scroll=ft.ScrollMode.AUTO,
                          width=860, height=640),
        actions=actions)


def construire(page, get_ue, notifier, sur_changement=None, scan_toutes=None,
               sur_navigation=None):
    """Retourne (contrôle de la vue, fonction de rafraîchissement).

    `sur_changement` répercute les modifications de la mémoire sur les autres
    vues. `scan_toutes` est le callback de scan Wikipédia des fiches.
    `sur_navigation` permet au badge UE d’ouvrir la vue correspondante.
    """
    # ---------------------------------------------------------- recherche
    f_recherche = ft.TextField(
        label="Rechercher sur Wikipédia", hint_text="Terme ou concept…",
        expand=True, on_submit=lambda e: lancer_recherche())
    lbl_rech = ft.Text("", size=12, color=theme.MUTED, visible=False,
                       expand=True)
    barre_rech = ft.ProgressBar(visible=False)
    btn_tout_encyclo = ft.TextButton(
        "Tout à l'Encyclo", icon=ft.Icons.PLAYLIST_ADD, visible=False,
        on_click=lambda e: confirmer_injection_tous(e))
    resultats = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

    # Cases de sources, répliquées de l’ancienne interface (sources.json).
    def sources_disponibles():
        try:
            import recherche
            return recherche.charger_sources().get("sources", {})
        except Exception:
            return {}

    disponibles = sources_disponibles() or {
        "wikipedia_fr": {"actif": True}}
    cases_sources = {
        nom: ft.Checkbox(label=nom, value=bool(cfg.get("actif", True)))
        for nom, cfg in disponibles.items()}

    def ouvrir_url(url):
        def travail():
            try:
                os.startfile(url)          # navigateur par défaut (Windows)
            except Exception:
                pass
        threading.Thread(target=travail, daemon=True).start()

    def cartes_resultats(items):
        cartes = []
        for it in items:
            url = it.get("url") or ""
            texte = (it.get("texte") or "").strip()
            branche = it.get("branche") or ""
            est_psy = bool(it.get("psychologie"))
            cartes.append(ft.Container(
                content=ft.Column([
                    ft.Text(it.get("titre", ""), size=13,
                            weight=ft.FontWeight.BOLD),
                    ft.Text(it.get("source", ""), size=10, color=theme.MUTED,
                            visible=bool(it.get("source"))),
                    # Étiquette de prédiction disciplinaire (arborescence
                    # du Portail:Psychologie) : branche psy ou hors domaine.
                    ft.Container(
                        content=ft.Text(branche, size=10,
                                        color=theme.ACCENT if est_psy
                                        else theme.MUTED),
                        bgcolor=theme.PANEL,
                        border_radius=8, visible=bool(branche),
                        padding=ft.Padding(8, 2, 8, 2)),
                    ft.Text(texte[:240] + ("…" if len(texte) > 240 else ""),
                            size=12, color=theme.MUTED),
                    ft.Row([
                        ft.TextButton("Ouvrir l'article",
                                      on_click=lambda e, u=url:
                                      ouvrir_url(u)),
                        ft.TextButton(
                            "+ Encyclo",
                            on_click=lambda e, it=it: injecter(it)),
                    ], spacing=0),
                ], spacing=4),
                bgcolor=theme.PANEL_HAUT,
                border_radius=12, padding=12))
        return cartes

    def injecter(it):
        try:
            import memoire
            memoire.injecter_ressource(get_ue() or "Général", "definition",
                                       it.get("titre", ""),
                                       it.get("texte", ""))
            notifier(f"« {it.get('titre', '')} » ajouté à l'Encyclo.")
            rafraichir_glossaire()
            if sur_changement:
                sur_changement()
        except Exception as ex:
            notifier(f"Injection impossible : {ex}", erreur=True)

    # Derniers résultats de recherche : alimentent le bouton groupé
    # « Tout à l'Encyclo » (proposition + validation, jamais d'injection
    # automatique dans le glossaire).
    derniers_items = []

    def injecter_tous(items, dlg):
        page.pop_dialog()
        import memoire
        ue = get_ue() or "Général"
        ajoutes, echecs = 0, 0
        for it in items:
            try:
                memoire.injecter_ressource(ue, "definition",
                                           it.get("titre", ""),
                                           it.get("texte", ""))
                ajoutes += 1
            except Exception:
                echecs += 1
        rafraichir_glossaire()
        if sur_changement:
            sur_changement()
        msg = f"{ajoutes} résultat(s) ajouté(s) à l'Encyclo."
        if echecs:
            msg += f" {echecs} échec(s)."
        notifier(msg, erreur=bool(echecs and not ajoutes))

    def confirmer_injection_tous(_=None):
        if not derniers_items:
            return
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Ajouter {len(derniers_items)} résultat(s) "
                          f"à l'Encyclo ?"),
            content=ft.Text(
                "Chaque résultat sera injecté comme définition dans le "
                "glossaire (UE : " + (get_ue() or "Général") + ").\n"
                "Tu pourras les modifier ou les supprimer ensuite.",
                width=460),
            actions=[ft.TextButton("Annuler",
                                   on_click=lambda e: page.pop_dialog()),
                     ft.FilledButton(
                         "Tout ajouter",
                         on_click=lambda e: injecter_tous(derniers_items,
                                                          dlg))])
        page.show_dialog(dlg)

    def recherche_travail(q, sources):
        nonlocal derniers_items
        try:
            import recherche
            res = recherche.chercher(q, sources)
            items = agreger_resultats_recherche(res)
            derniers_items = items
            resultats.controls = cartes_resultats(items) or [ft.Text(
                "Aucun résultat.", size=12, color=theme.MUTED)]
            btn_tout_encyclo.visible = bool(items)
            lbl_rech.value = (f"{len(items)} résultat(s) pour « {q} » "
                              f"({len(res)} source(s)).")
        except Exception as ex:
            lbl_rech.value = f"Recherche impossible : {ex}"
        finally:
            lbl_rech.visible = True
            barre_rech.visible = False
            page.update()

    def lancer_recherche(_=None):
        q = (f_recherche.value or "").strip()
        if not q:
            return
        sources = [n for n, case in cases_sources.items() if case.value]
        if not sources:
            notifier("Coche au moins une source de recherche.", erreur=True)
            return
        lbl_rech.value = f"Recherche de « {q} »…"
        lbl_rech.visible = True
        barre_rech.visible = True
        page.update()
        threading.Thread(target=recherche_travail, args=(q, sources),
                         daemon=True).start()

    carte_recherche = ft.Container(
        content=ft.Column([
            ft.Row([
                ft.Icon(ft.Icons.PUBLIC, color=theme.ACCENT),
                ft.Text("Recherche Wikipédia", size=15,
                        weight=ft.FontWeight.BOLD),
            ], spacing=8),
            f_recherche,
            ft.FilledButton(
                "Rechercher", icon=ft.Icons.SEARCH,
                style=theme.style_bouton_secondaire(), expand=True,
                on_click=lancer_recherche),
            ft.Text("Sources :", size=12, color=theme.MUTED),
            ft.Row(list(cases_sources.values()), wrap=True, spacing=4,
                   run_spacing=4),
            barre_rech, lbl_rech, btn_tout_encyclo,
            ft.Container(height=1, bgcolor=theme.hexc(theme.LIGNE)),
            resultats,
        ], spacing=10, expand=True,
           horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        bgcolor=theme.PANEL, border_radius=theme.RAYON_CARTE,
        border=theme.bordure(1, theme.LIGNE),
        padding=18, min_height=theme.HAUTEUR_MIN_CARTE,
        shadow=theme.OMBRE_CARTE_SOMBRE)

    # ---------------------------------------------------------- glossaire
    stats = ft.Row(spacing=10, wrap=True, run_spacing=8)
    f_filtre = ft.TextField(label="Filtrer le glossaire",
                            on_change=lambda e: maj_liste_glossaire())
    f_ue_qcm = ft.Dropdown(
        label="UE du QCM", value="Toutes les UE", width=260, text_size=13,
        tooltip="Choisis l'UE dont les notions seront interrogées par le "
                "QCM « Réviser » (Toutes les UE par défaut).",
        options=[ft.dropdown.Option("Toutes les UE")])
    f_nb_qcm = ft.Dropdown(
        label="Questions", value="10", width=120, text_size=13,
        tooltip="Nombre de questions du QCM.",
        options=[ft.dropdown.Option(v) for v in ("5", "10", "15", "20")])
    cb_revoir_qcm = ft.Checkbox(
        label="À revoir uniquement", value=False,
        tooltip="Ne poser que les questions sur les notions marquées "
                "« à revoir ».")
    liste_glossaire = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO,
                                expand=True)

    def donnees_glossaire():
        try:
            import memoire
            m = memoire.charger()
        except Exception:
            m = {"glossaire": {}, "auteurs": {}, "journal": []}
        entrees = sorted(m["glossaire"].items(),
                         key=lambda kv: -kv[1].get("occurrences", 1))
        stats_fiches = len(m.get("journal", []))
        confirms = sum(1 for e in m["glossaire"].values()
                       if e.get("occurrences", 1) > 1)
        return entrees, stats_fiches, confirms, len(m.get("auteurs", {}))

    def maj_stats(entrees, fiches, confirms, auteurs):
        def pastille(valeur, label, couleur):
            return ft.Container(
                content=ft.Column([
                    ft.Text(str(valeur), size=18, weight=ft.FontWeight.BOLD,
                            color=theme.hexc(couleur)),
                    ft.Text(label, size=10, color=theme.MUTED),
                ], spacing=0),
                bgcolor=theme.PANEL_HAUT, border_radius=12,
                padding=ft.Padding(12, 7, 12, 7), min_width=82)
        stats.controls = [
            pastille(fiches, "fiches", theme.ACCENT),
            pastille(len(entrees), "termes", "#FF00A8E8"),
            pastille(confirms, "confirmés", theme.VERT),
            pastille(auteurs, "auteurs", "#FFFFB020")]

    # -------------------------------------------------- gestion du glossaire
    selection = {}       # cle -> type d'entrée (sélection en cours)
    courantes = {}       # cle -> type des entrées affichées (filtre)

    def _ues():
        try:
            import parametres
            return list(parametres.ues())
        except Exception:
            return ["Général"]

    def _apres_modification():
        rafraichir_glossaire()
        if sur_changement:
            sur_changement()

    def _basculer(cle, type_r, e):
        if e.control.value:
            selection[cle] = type_r
        else:
            selection.pop(cle, None)
        maj_barre_gestion()

    def _supprimer(cles, dlg=None):
        import memoire
        if dlg is not None:
            page.pop_dialog()
        supprimes = 0
        for cle, type_r in cles.items():
            if memoire.supprimer_entree(cle, type_r):
                supprimes += 1
        for cle in cles:
            selection.pop(cle, None)
        notifier(f"{supprimes} entrée(s) supprimée(s) du glossaire.")
        _apres_modification()

    def confirmer_suppression(cles):
        if not cles:
            return
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Supprimer {len(cles)} entrée(s) ?"),
            content=ft.Text("Cette action est définitive.", width=460),
            actions=[ft.TextButton(
                "Annuler", on_click=lambda e: page.pop_dialog()),
                ft.FilledButton("Supprimer",
                                bgcolor=ft.Colors.RED_700,
                                on_click=lambda e: _supprimer(cles, dlg))])
        page.show_dialog(dlg)

    def _enregistrer_modif(cle, f_terme, f_def, f_ue):
        import memoire
        page.pop_dialog()
        if memoire.modifier_entree(cle, terme=f_terme.value,
                                   definition=f_def.value, ue=f_ue.value):
            try:
                from apprentissage import enregistrer_correction
                enregistrer_correction(cle, f_terme.value, ue=f_ue.value)
            except Exception:
                pass       # la correction principale reste enregistrée
            notifier("Entrée corrigée.")
            selection.pop(cle, None)
            _apres_modification()
        else:
            notifier("Entrée introuvable.", erreur=True)

    def modifier_entree(cle, entree):
        f_terme = ft.TextField(value=entree.get("terme", ""),
                               label="Terme", expand=True)
        f_def = ft.TextField(value=entree.get("definition", ""),
                             label="Définition", multiline=True,
                             min_lines=3, expand=True)
        f_ue = ft.Dropdown(value=entree.get("ue", "Général"),
                           options=[ft.dropdown.Option(u) for u in _ues()],
                           expand=True)
        dlg = ft.AlertDialog(
            modal=True, title=ft.Text("Modifier l'entrée"),
            content=ft.Column([f_terme, f_def, f_ue], spacing=10,
                              width=520, height=340,
                              scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton(
                "Annuler", on_click=lambda e: page.pop_dialog()),
                ft.FilledButton(
                    "Enregistrer",
                    on_click=lambda e: _enregistrer_modif(
                        cle, f_terme, f_def, f_ue))])
        page.show_dialog(dlg)

    def nettoyer_vides():
        """Supprime les entrées sans définition exploitable."""
        import memoire
        m = memoire.charger()
        vides = {cle: e.get("type", "definition")
                 for cle, e in m["glossaire"].items()
                 if len((e.get("definition") or "").strip()) < 30}
        if not vides:
            notifier("Aucune entrée vide à nettoyer.")
            return
        confirmer_suppression(vides)

    def proposer_nettoyage(candidats):
        """Propose chaque candidat hors sujet avec sa propre confirmation."""
        etat = {"index": 0, "supprimes": 0, "conservees": 0}
        lbl_progression = ft.Text(size=11, color=theme.MUTED)
        lbl_titre = ft.Text(size=17, weight=ft.FontWeight.BOLD,
                            selectable=True)
        lbl_detail = ft.Text(size=12, selectable=True)
        lbl_raison = ft.Text(size=12, color=theme.MUTED, selectable=True)
        btn_garder = ft.FilledTonalButton(
            "Garder cette entrée", on_click=lambda e: decision(False))
        btn_supprimer = ft.FilledButton(
            "Supprimer cette entrée", bgcolor=ft.Colors.RED_700,
            on_click=lambda e: decision(True))
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Nettoyer les entrées indésirables"),
            content=ft.Column([
                lbl_progression,
                lbl_titre,
                lbl_detail,
                lbl_raison,
                ft.Text(
                    "La détection est une suggestion : rien n'est supprimé "
                    "sans ton accord, une entrée à la fois.",
                    size=11, color=theme.MUTED),
            ], spacing=10, width=620, height=350,
                scroll=ft.ScrollMode.AUTO),
            actions=[
                ft.TextButton("Annuler", on_click=lambda e: annuler()),
                btn_garder, btn_supprimer,
            ])

        def terminer_ou_annuler(annule=False):
            page.pop_dialog()
            if annule:
                notifier(
                    f"Nettoyage interrompu : {etat['supprimes']} entrée(s) "
                    f"supprimée(s), {etat['conservees']} conservée(s).")
            else:
                notifier(
                    f"Nettoyage terminé : {etat['supprimes']} entrée(s) "
                    f"supprimée(s), {etat['conservees']} conservée(s).")
            _apres_modification()

        def annuler():
            terminer_ou_annuler(annule=True)

        def afficher():
            if etat["index"] >= len(candidats):
                terminer_ou_annuler()
                return
            candidat = candidats[etat["index"]]
            type_label = ("auteur" if candidat["type"] == "auteur"
                          else "entrée")
            lbl_progression.value = (
                f"Proposition {etat['index'] + 1}/{len(candidats)} "
                f"· {type_label} · UE : {candidat['ue']}")
            lbl_titre.value = candidat["terme"]
            lbl_detail.value = candidat["definition"] or "(sans définition)"
            lbl_raison.value = candidat["raison"]

        def decision(supprimer):
            if etat["index"] >= len(candidats):
                return
            candidat = candidats[etat["index"]]
            if supprimer:
                import memoire
                if memoire.supprimer_entree(candidat["cle"],
                                            candidat["type"]):
                    etat["supprimes"] += 1
                    try:
                        from apprentissage import enregistrer_decision
                        enregistrer_decision(
                            candidat["cle"], candidat["type"], "exclure",
                            ue=candidat["ue"], raison=candidat["raison"])
                    except Exception:
                        pass
                else:
                    notifier("Entrée introuvable ; elle a peut-être déjà été "
                             "supprimée.", erreur=True)
            else:
                etat["conservees"] += 1
                try:
                    from apprentissage import enregistrer_decision
                    enregistrer_decision(
                        candidat["cle"], candidat["type"], "conserver",
                        ue=candidat["ue"])
                except Exception:
                    pass
            etat["index"] += 1
            afficher()
            page.update()

        page.show_dialog(dlg)
        afficher()
        page.update()
        return dlg

    def nettoyer_indesirables():
        """Scanne toute la mémoire et propose une validation individuelle."""
        import memoire
        from nettoyage import candidats_indesirables
        candidats = candidats_indesirables(memoire.charger())
        if not candidats:
            notifier("Aucune entrée clairement hors psychologie détectée. "
                     "Les entrées ambiguës sont conservées.")
            return
        proposer_nettoyage(candidats)

    def basculer_tout(_=None):
        if courantes and all(cle in selection for cle in courantes):
            selection.clear()
        else:
            selection.update(courantes)
        rafraichir_glossaire()

    def maj_barre_gestion():
        n = len(selection)
        lbl_selection.value = f"{n} entrée(s) sélectionnée(s)" if n else ""
        btn_supprimer.disabled = n == 0

    def maj_ues_qcm(entrees):
        from revision import ues_glossaire
        autres = sorted(set(_ues()) | set(ues_glossaire(dict(entrees))),
                        key=lambda u: u.casefold())
        valeurs = ["Toutes les UE"] + autres
        if f_ue_qcm.value not in valeurs:
            f_ue_qcm.value = "Toutes les UE"
        f_ue_qcm.options = [ft.dropdown.Option(v) for v in valeurs]

    def naviguer_article(cle):
        """Ouvre une autre entrée depuis un lien du dialogue article."""
        page.pop_dialog()
        ouvrir_article(cle)

    def ouvrir_article(cle, entree=None):
        """Ouvre une entrée en grand : article complet illustré si présent."""
        import memoire
        if entree is None:
            entree = memoire.charger().get("glossaire", {}).get(cle) or {}
        dlg = dialogue_article(
            page, cle, entree, ouvrir_url=ouvrir_url,
            generer=lambda: generer_article_a_la_demande(cle),
            naviguer=naviguer_article)
        page.show_dialog(dlg)
        page.update()
        return dlg

    def generer_article_a_la_demande(cle):
        """Génère le contenu d’une entrée à la demande, puis rouvre le dialogue."""
        btn_enrichir.disabled = True
        barre_enrichir_progress.visible = True
        lbl_enrichir.visible = True
        lbl_enrichir.value = "Génération de l’article…"
        page.update()

        def travail():
            try:
                import memoire
                import glossaire_enrichir
                entree = memoire.charger().get("glossaire", {}).get(cle) or {}
                glossaire_enrichir.enrichir_entree(
                    cle, entree, avec_article=True)
                notifier(f"« {entree.get('terme') or cle} » enrichi.")
            except Exception as ex:
                notifier(f"Génération impossible : {ex}", erreur=True)
            finally:
                btn_enrichir.disabled = False
                lbl_enrichir.value = ""
                lbl_enrichir.visible = False
                barre_enrichir_progress.visible = False
                rafraichir_glossaire()
                ouvrir_article(cle)

        threading.Thread(target=travail, daemon=True).start()

    def lancer_enrichissement(_=None):
        """Génère concise + article illustré pour tout le glossaire."""
        btn_enrichir.disabled = True
        barre_enrichir_progress.visible = True
        lbl_enrichir.visible = True
        lbl_enrichir.value = "Enrichissement du glossaire…"
        page.update()
        threading.Thread(target=travail_enrichissement, daemon=True).start()

    def travail_enrichissement():
        try:
            import glossaire_enrichir

            def progression(index, total, terme):
                lbl_enrichir.value = f"{index}/{total} · {terme}"
                barre_enrichir_progress.value = index / total if total else 0
                page.update()

            stats = glossaire_enrichir.enrichir_glossaire(
                avec_article=True, progression=progression, workers=4)
            message = (f"Enrichi : {stats['concises']} définition(s) concise(s), "
                       f"{stats['articles']} article(s) illustré(s).")
            if stats["echecs"]:
                message += f" {len(stats['echecs'])} entrée(s) en échec."
            notifier(message, erreur=not stats["traitees"])
            lbl_enrichir.value = message
        except Exception as ex:
            lbl_enrichir.value = f"Enrichissement impossible : {ex}"
            notifier(f"Enrichissement impossible : {ex}", erreur=True)
        finally:
            btn_enrichir.disabled = False
            lbl_enrichir.visible = False
            barre_enrichir_progress.visible = False
            rafraichir_glossaire()

    btn_enrichir = ft.FilledTonalButton(
        "Enrichir le glossaire", icon=ft.Icons.AUTO_AWESOME,
        tooltip="Définition concise pour les fiches + article complet "
                "illustré pour chaque entrée (Wikipédia + Pixabay, "
                "stocké en local)",
        style=theme.style_bouton_secondaire(),
        on_click=lancer_enrichissement)
    barre_enrichir_progress = ft.ProgressBar(expand=True, visible=False)
    lbl_enrichir = ft.Text("", size=12, color=theme.MUTED, expand=True,
                           visible=False)
    barre_enrichir = ft.Column([
        ft.Row([btn_enrichir, barre_enrichir_progress], spacing=10),
        lbl_enrichir,
    ], spacing=4)

    def maj_liste_glossaire():
        entrees, fiches, confirms, auteurs = donnees_glossaire()
        maj_stats(entrees, fiches, confirms, auteurs)
        maj_ues_qcm(entrees)
        filtre = (f_filtre.value or "").strip().lower()
        cartes = []
        courantes.clear()
        for cle, e in entrees:
            terme = e.get("terme", "")
            definition = e.get("definition", "")
            if filtre and filtre not in terme.lower() \
                    and filtre not in definition.lower():
                continue
            type_r = e.get("type", "definition")
            courantes[cle] = type_r
            if cle in selection:
                selection[cle] = type_r
            occ = e.get("occurrences", 1)
            ue = e.get("ue", "")
            concise = e.get("definition_concise") or ""
            apercu = concise or definition
            if len(apercu) > 220:
                apercu = apercu[:217].rstrip() + "…"
            cartes.append(ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Checkbox(
                            value=cle in selection,
                            on_change=lambda e, c=cle, t=type_r:
                            _basculer(c, t, e)),
                        ft.Icon(ft.Icons.MENU_BOOK_OUTLINED, size=18,
                                color=theme.ACCENT),
                        ft.Text(terme, size=15, weight=ft.FontWeight.BOLD,
                                expand=True),
                        ft.IconButton(
                            icon=ft.Icons.OPEN_IN_FULL, icon_size=18,
                            tooltip="Ouvrir l’article complet en grand",
                            on_click=lambda e, c=cle, en=e:
                            ouvrir_article(c, en)),
                        ft.TextButton(
                            "Modifier",
                            on_click=lambda e, c=cle, en=e:
                            modifier_entree(c, en)),
                        ft.Container(
                            content=ft.Text(f"×{occ}", size=11,
                                            color=theme.hexc(theme.VERT),
                                            weight=ft.FontWeight.BOLD),
                            bgcolor="#FF173A38", border_radius=99,
                            padding=ft.Padding(8, 2, 8, 2)),
                    ]),
                    ft.Text((ue + " · ") if ue else "", size=12,
                            color=theme.MUTED, visible=bool(ue)),
                    ft.Text(apercu, size=13, color=theme.TEXTE),
                ], spacing=4),
                bgcolor=theme.PANEL_HAUT,
                border=theme.bordure(1, theme.LIGNE),
                border_radius=12, padding=ft.Padding(12, 10, 12, 10),
                on_click=lambda e, c=cle, en=e: ouvrir_article(c, en)))
        liste_glossaire.controls = cartes or [ft.Text(
            "Aucune entrée. Génére des fiches ou complète depuis Wikipédia.",
            size=12, color=theme.MUTED)]
        maj_barre_gestion()

    lbl_selection = ft.Text("", size=11, color=theme.MUTED)
    btn_supprimer = ft.TextButton(
        "Supprimer la sélection", icon=ft.Icons.DELETE_OUTLINED,
        style=theme.style_bouton_texte(),
        on_click=lambda e: confirmer_suppression(dict(selection)))
    btn_nettoyer = ft.TextButton(
        "Nettoyer les entrées vides", icon=ft.Icons.CLEANING_SERVICES,
        style=theme.style_bouton_texte(), on_click=lambda e: nettoyer_vides())
    btn_nettoyer_indesirables = ft.TextButton(
        "Nettoyer les entrées indésirables",
        icon=ft.Icons.FACT_CHECK, style=theme.style_bouton_texte(),
        tooltip="Scanne tout le glossaire et propose une confirmation une par une",
        on_click=lambda e: nettoyer_indesirables())
    barre_gestion = ft.Row([
        ft.TextButton("Tout sélectionner / rien",
                      style=theme.style_bouton_texte(), on_click=basculer_tout),
        btn_supprimer, btn_nettoyer, btn_nettoyer_indesirables,
        lbl_selection,
    ], spacing=4, wrap=True, run_spacing=4)

    def rafraichir_glossaire():
        maj_liste_glossaire()
        page.update()

    # ------------------------------------- scan Wikipédia de toutes les fiches
    scan_controls = []
    if scan_toutes:
        lbl_scan = ft.Text("", size=12, color=theme.MUTED, visible=False,
                           expand=True)
        barre_scan = ft.ProgressBar(visible=False)
        btn_scan = ft.FilledTonalButton(
            "Scanner mes fiches avec Wikipédia", icon=ft.Icons.MANAGE_SEARCH,
            style=theme.style_bouton_secondaire(),
            tooltip="Scanne les définitions et explications de toutes tes "
                    "fiches et produit de la data dans le glossaire",
            on_click=lambda e: lancer_scan())
        scan_controls = [btn_scan, barre_scan, lbl_scan]

        def lancer_scan(_=None):
            btn_scan.disabled = True
            lbl_scan.visible = True
            lbl_scan.value = "Scan de toutes tes fiches…"
            barre_scan.visible = True
            page.update()
            threading.Thread(target=scan_travail, daemon=True).start()

        def scan_travail():
            from scanner_wikipedia import message_stats
            try:
                def progression(msg):
                    lbl_scan.value = msg
                    page.update()
                stats = scan_toutes(progression)
                lbl_scan.value = message_stats(stats)
                notifier(message_stats(stats))
                rafraichir_glossaire()
                if sur_changement:
                    sur_changement()
            except Exception as ex:
                lbl_scan.value = f"Erreur de scan : {ex}"
                notifier(f"Erreur de scan : {ex}", erreur=True)
            finally:
                btn_scan.disabled = False
                barre_scan.visible = False
                page.update()

    def lancer_qcm(_=None):
        import memoire
        from . import qcm
        qcm.ouvrir_qcm(page, memoire.charger().get("glossaire", {}), notifier,
                       ue=f_ue_qcm.value, nombre=int(f_nb_qcm.value or 10),
                       a_revoir_seulement=cb_revoir_qcm.value)

    def injecter_base_psychologie(_=None):
        from base_psychologie import injecter_dans_memoire
        try:
            resultat = injecter_dans_memoire()
            notifier(
                f"Base psychologie : {len(resultat['ajoutees'])} notion(s) "
                f"ajoutée(s), {len(resultat['ignorees'])} déjà présente(s).")
            rafraichir_glossaire()
            if sur_changement:
                sur_changement()
        except Exception as ex:
            notifier(f"Injection de la base impossible : {ex}", erreur=True)

    def montrer_progression(_=None):
        import memoire
        import progression

        glossaire = memoire.charger().get("glossaire", {})
        resumes = progression.resumes_ues(glossaire)
        if not resumes:
            notifier("Le glossaire est vide : injecte la base psychologie "
                     "ou complète-le avant de consulter la progression.")
            return None
        resumes_global = progression.resume_par_ue(glossaire)
        colonnes = [
            ft.DataColumn(ft.Text(titre, size=11, weight=ft.FontWeight.BOLD))
            for titre in ("UE", "Acquis", "À revoir", "En cours",
                          "Non vus", "Total", "Réussite")
        ]
        lignes = []
        for nom_ue, resume in [("Toutes les UE", resumes_global),
                               *resumes.items()]:
            lignes.append(ft.DataRow(cells=[
                ft.DataCell(ft.Text(nom_ue, size=11)),
                ft.DataCell(ft.Text(str(resume["acquis"]), size=11,
                                    color=theme.VERT)),
                ft.DataCell(ft.Text(str(resume["a_revoir"]), size=11,
                                    color=theme.DANGER)),
                ft.DataCell(ft.Text(str(resume["en_cours"]), size=11)),
                ft.DataCell(ft.Text(str(resume["non_vus"]), size=11,
                                    color=theme.MUTED)),
                ft.DataCell(ft.Text(str(resume["total"]), size=11)),
                ft.DataCell(ft.Text(f"{resume['pourcentage']} %", size=11,
                                    color=theme.ACCENT)),
            ]))
        tableau = ft.DataTable(columns=colonnes, rows=lignes)
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Notions acquises par UE"),
            content=ft.Column([
                ft.Text(
                    "Deux bonnes réponses consécutives marquent une notion "
                    "acquise. Les QCM priorisent les notions à revoir.",
                    size=11, color=theme.MUTED),
                tableau,
            ], spacing=12, width=720, height=360,
                scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton("Fermer", on_click=lambda e: page.pop_dialog())],
        )
        page.show_dialog(dlg)
        page.update()
        return dlg

    carte_glossaire = ft.Container(
        content=ft.Column([
            ft.Row([
                ft.Text("Glossaire appris (Encyclo)", size=15,
                        weight=ft.FontWeight.BOLD),
                f_ue_qcm,
            ], spacing=8, wrap=True, run_spacing=8,
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Row([
                ft.TextButton(
                    "Base psychologie", icon=ft.Icons.MENU_BOOK_OUTLINED,
                    style=theme.style_bouton_texte(),
                    tooltip="Ajoute les notions de départ sans remplacer "
                            "tes entrées existantes",
                    on_click=injecter_base_psychologie),
                ft.TextButton("Notions acquises", on_click=montrer_progression,
                              style=theme.style_bouton_texte()),
                ft.FilledTonalButton(
                    "Réviser (QCM)", on_click=lancer_qcm,
                    style=theme.style_bouton_secondaire()),
                f_nb_qcm,
                cb_revoir_qcm,
                ft.IconButton(icon=ft.Icons.REFRESH,
                              tooltip="Actualiser",
                              on_click=lambda e: rafraichir_glossaire()),
            ], spacing=8, wrap=True, run_spacing=8),
            stats,
            f_filtre,
            barre_enrichir,
            barre_gestion,
            *scan_controls,
            ft.Container(height=1, bgcolor=theme.hexc(theme.LIGNE)),
            liste_glossaire,
        ], spacing=10, expand=True,
           horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        bgcolor=theme.PANEL, border_radius=theme.RAYON_CARTE,
        border=theme.bordure(1, theme.LIGNE),
        padding=18, min_height=theme.HAUTEUR_MIN_CARTE,
        shadow=theme.OMBRE_CARTE_SOMBRE, expand=True)

    # rafraîchit au premier affichage
    rafraichir_glossaire()

    def badge_qcm(_=None):
        """Badge « QCM » : ouvre le QCM de révision du glossaire.

        Si une UE de cognition existe, le QCM est pré-filtré sur cette UE ;
        sinon il porte sur toutes les UE.
        """
        import memoire
        candidats = _ues() + [
            e.get("ue") for e in memoire.charger().get("glossaire", {}).values()
        ]
        cible = next((nom for nom in candidats
                      if nom and "cognit" in nom.casefold()), None)
        f_ue_qcm.value = cible or "Toutes les UE"
        lancer_qcm()

    def badge_cours(_=None):
        if scan_toutes:
            lancer_scan()
        else:
            notifier("Le scan des cours n’est pas disponible dans cette vue.")

    def badge_idees(_=None):
        page.run_task(f_filtre.focus)
        page.update()

    def badge_ue(_=None):
        if sur_navigation:
            sur_navigation("ue")
        else:
            notifier("Ouvre l’onglet UE pour gérer tes unités d’enseignement.")

    def badge_sources(_=None):
        page.run_task(f_recherche.focus)
        page.update()

    bandeau = logos.bandeau_encyclo(
        page,
        actions={"QCM": badge_qcm, "Cours": badge_cours,
                 "Idées": badge_idees, "UE": badge_ue,
                 "Sources": badge_sources},
        tooltips={
            "QCM": "Ouvrir le QCM de révision du glossaire",
            "Cours": "Scanner mes fiches de cours avec Wikipédia",
            "Idées": "Filtrer les notions et idées du glossaire",
            "UE": "Ouvrir la gestion des unités d’enseignement",
            "Sources": "Rechercher une source Wikipédia",
        })
    vue = ft.Column([
        bandeau,
        ft.ResponsiveRow([
            ft.Container(content=carte_recherche,
                         col={"xs": 10, "md": 10, "lg": 4}),
            ft.Container(content=carte_glossaire,
                         col={"xs": 10, "md": 10, "lg": 6}),
        ], columns=10, spacing=theme.ESPACEMENT_GRILLE,
           run_spacing=theme.ESPACEMENT_GRILLE, expand=True,
           vertical_alignment=ft.CrossAxisAlignment.START),
    ], spacing=theme.ESPACEMENT_GRILLE, expand=True,
       horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    return vue, rafraichir_glossaire
