# -*- coding: utf-8 -*-
"""
Vue « Encyclo » de l'interface Flet :
  - recherche Wikipédia (résultats cliquables, injection dans le glossaire)
  - glossaire appris par la mémoire (stats, filtre, définitions)

Réutilise recherche.py (sources ouvertes) et memoire.py (Encyclo) —
aucune donnée dupliquée.
"""
import os
import threading

import flet as ft

from . import theme


def construire(page, get_ue, notifier, sur_changement=None, scan_toutes=None):
    """Retourne (contrôle de la vue, fonction de rafraîchissement).

    sur_changement : appelé après toute modification de la mémoire
    (injection), pour répercuter sur les autres vues.
    scan_toutes : callback optionnel (progression) -> stats, qui scanne
    toutes les fiches enregistrées avec Wikipédia pour produire de la data.
    """
    # ---------------------------------------------------------- recherche
    f_recherche = ft.TextField(
        label="Rechercher sur Wikipédia", hint_text="Terme ou concept…",
        expand=True, on_submit=lambda e: lancer_recherche())
    lbl_rech = ft.Text("", size=12, color=theme.MUTED, visible=False,
                       expand=True)
    barre_rech = ft.ProgressBar(visible=False)
    resultats = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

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
            cartes.append(ft.Container(
                content=ft.Column([
                    ft.Text(it.get("titre", ""), size=13,
                            weight=ft.FontWeight.BOLD),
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

    def recherche_travail(q):
        try:
            import recherche
            res = recherche.chercher(q, ["wikipedia_fr"])
            items = res.get("wikipedia_fr") or []
            resultats.controls = cartes_resultats(items) or [ft.Text(
                "Aucun résultat.", size=12, color=theme.MUTED)]
            lbl_rech.value = f"{len(items)} résultat(s) pour « {q} »."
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
        lbl_rech.value = f"Recherche de « {q} »…"
        lbl_rech.visible = True
        barre_rech.visible = True
        page.update()
        threading.Thread(target=recherche_travail, args=(q,),
                         daemon=True).start()

    carte_recherche = ft.Container(
        content=ft.Column([
            ft.Text("Recherche Wikipédia", size=15,
                    weight=ft.FontWeight.BOLD),
            ft.Row([f_recherche,
                    ft.FilledButton("Rechercher", icon=ft.Icons.SEARCH,
                                    style=theme.STYLE_BOUTON,
                                    on_click=lancer_recherche)]),
            barre_rech, lbl_rech,
            ft.Divider(),
            resultats,
        ], spacing=10, expand=True),
        bgcolor=theme.PANEL, border_radius=16,
        padding=18, shadow=theme.OMBRE_CARTE_SOMBRE)

    # ---------------------------------------------------------- glossaire
    stats = ft.Row(spacing=16)
    f_filtre = ft.TextField(label="Filtrer le glossaire", expand=True,
                            on_change=lambda e: maj_liste_glossaire())
    liste_glossaire = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO,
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
        def pastille(valeur, label):
            return ft.Column([
                ft.Text(str(valeur), size=17, weight=ft.FontWeight.BOLD,
                        color=theme.hexc(theme.ACCENT)),
                ft.Text(label, size=10, color=theme.MUTED),
            ], spacing=0)
        stats.controls = [
            pastille(fiches, "fiches"), pastille(len(entrees), "termes"),
            pastille(confirms, "confirmés"), pastille(auteurs, "auteurs")]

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
            content=ft.Text("Cette action est définitive."),
            actions=[ft.TextButton(
                "Annuler", on_click=lambda e: page.pop_dialog()),
                ft.FilledButton("Supprimer",
                                on_click=lambda e: _supprimer(cles, dlg))])
        page.show_dialog(dlg)

    def _enregistrer_modif(cle, f_terme, f_def, f_ue):
        import memoire
        page.pop_dialog()
        if memoire.modifier_entree(cle, terme=f_terme.value,
                                   definition=f_def.value, ue=f_ue.value):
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

    def maj_liste_glossaire():
        entrees, fiches, confirms, auteurs = donnees_glossaire()
        maj_stats(entrees, fiches, confirms, auteurs)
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
            cartes.append(ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Checkbox(
                            value=cle in selection,
                            on_change=lambda e, c=cle, t=type_r:
                            _basculer(c, t, e)),
                        ft.Text(terme, size=13, weight=ft.FontWeight.BOLD,
                                expand=True),
                        ft.TextButton(
                            "Modifier",
                            on_click=lambda e, c=cle, en=e:
                            modifier_entree(c, en)),
                        ft.Container(
                            content=ft.Text(f"×{occ}", size=10,
                                            color=theme.hexc(theme.VERT),
                                            weight=ft.FontWeight.BOLD),
                            bgcolor="#FF173A38", border_radius=99,
                            padding=ft.Padding(8, 2, 8, 2)),
                    ]),
                    ft.Text((ue + " · ") if ue else "", size=10,
                            color=theme.MUTED, visible=bool(ue)),
                    ft.Text(definition, size=12, selectable=True),
                ], spacing=3),
                bgcolor=theme.PANEL_HAUT,
                border_radius=12, padding=ft.Padding(12, 8, 12, 8)))
        liste_glossaire.controls = cartes or [ft.Text(
            "Aucune entrée. Génére des fiches ou complète depuis Wikipédia.",
            size=12, color=theme.MUTED)]
        maj_barre_gestion()

    lbl_selection = ft.Text("", size=11, color=theme.MUTED)
    btn_supprimer = ft.TextButton(
        "Supprimer la sélection", icon=ft.Icons.DELETE_OUTLINED,
        on_click=lambda e: confirmer_suppression(dict(selection)))
    btn_nettoyer = ft.TextButton(
        "Nettoyer les entrées vides", icon=ft.Icons.CLEANING_SERVICES,
        on_click=lambda e: nettoyer_vides())
    barre_gestion = ft.Row([
        ft.TextButton("Tout sélectionner / rien", on_click=basculer_tout),
        btn_supprimer, btn_nettoyer, lbl_selection,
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
            style=theme.STYLE_BOUTON,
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
        qcm.ouvrir_qcm(page, memoire.charger().get("glossaire", {}), notifier)

    carte_glossaire = ft.Container(
        content=ft.Column([
            ft.Row([
                ft.Text("Glossaire appris (Encyclo)", size=15,
                        weight=ft.FontWeight.BOLD, expand=True),
                ft.FilledTonalButton("Réviser (QCM)", on_click=lancer_qcm),
                ft.IconButton(icon=ft.Icons.REFRESH,
                              tooltip="Actualiser",
                              on_click=lambda e: rafraichir_glossaire()),
            ]),
            stats,
            f_filtre,
            barre_gestion,
            *scan_controls,
            ft.Divider(),
            liste_glossaire,
        ], spacing=10, expand=True),
        bgcolor=theme.PANEL, border_radius=16,
        padding=18, shadow=theme.OMBRE_CARTE_SOMBRE, expand=True)

    # rafraîchit au premier affichage
    rafraichir_glossaire()

    vue = ft.ResponsiveRow([
        ft.Container(content=carte_recherche, col={"xs": 10, "md": 5, "lg": 4}),
        ft.Container(content=carte_glossaire, col={"xs": 10, "md": 5, "lg": 6}),
    ], columns=10, spacing=16, expand=True,
       vertical_alignment=ft.CrossAxisAlignment.START)
    return vue, rafraichir_glossaire
