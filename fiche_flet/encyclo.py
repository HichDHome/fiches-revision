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


def construire(page, get_ue, notifier, sur_changement=None):
    """Retourne (contrôle de la vue, fonction de rafraîchissement).

    sur_changement : appelé après toute modification de la mémoire
    (injection), pour répercuter sur les autres vues.
    """
    # ---------------------------------------------------------- recherche
    f_recherche = ft.TextField(
        label="Rechercher sur Wikipédia", hint_text="Terme ou concept…",
        expand=True, on_submit=lambda e: lancer_recherche())
    lbl_rech = ft.Text("", size=12, color=theme.GRIS_TEXTE, visible=False,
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
                            size=12, color=theme.GRIS_TEXTE),
                    ft.Row([
                        ft.TextButton("Ouvrir l'article",
                                      on_click=lambda e, u=url:
                                      ouvrir_url(u)),
                        ft.TextButton(
                            "+ Encyclo",
                            on_click=lambda e, it=it: injecter(it)),
                    ], spacing=0),
                ], spacing=4),
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
                border_radius=10, padding=12))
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
                "Aucun résultat.", size=12, color=theme.GRIS_TEXTE)]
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
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW, border_radius=12,
        padding=16, shadow=theme.OMBRE_CARTE)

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
        entrees = sorted(m["glossaire"].values(),
                         key=lambda e: -e.get("occurrences", 1))
        stats_fiches = len(m.get("journal", []))
        confirms = sum(1 for e in entrees if e.get("occurrences", 1) > 1)
        return entrees, stats_fiches, confirms, len(m.get("auteurs", {}))

    def maj_stats(entrees, fiches, confirms, auteurs):
        def pastille(valeur, label):
            return ft.Column([
                ft.Text(str(valeur), size=17, weight=ft.FontWeight.BOLD,
                        color=theme.hexc(theme.BLEU)),
                ft.Text(label, size=10, color=theme.GRIS_TEXTE),
            ], spacing=0)
        stats.controls = [
            pastille(fiches, "fiches"), pastille(len(entrees), "termes"),
            pastille(confirms, "confirmés"), pastille(auteurs, "auteurs")]

    def maj_liste_glossaire():
        entrees, fiches, confirms, auteurs = donnees_glossaire()
        maj_stats(entrees, fiches, confirms, auteurs)
        filtre = (f_filtre.value or "").strip().lower()
        cartes = []
        for e in entrees:
            terme = e.get("terme", "")
            definition = e.get("definition", "")
            if filtre and filtre not in terme.lower() \
                    and filtre not in definition.lower():
                continue
            occ = e.get("occurrences", 1)
            ue = e.get("ue", "")
            cartes.append(ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Text(terme, size=13, weight=ft.FontWeight.BOLD,
                                expand=True),
                        ft.Container(
                            content=ft.Text(f"×{occ}", size=10,
                                            color=theme.hexc(theme.TEAL),
                                            weight=ft.FontWeight.BOLD),
                            bgcolor="#FFE6F4F2", border_radius=99,
                            padding=ft.Padding(8, 2, 8, 2)),
                    ]),
                    ft.Text((ue + " · ") if ue else "", size=10,
                            color=theme.GRIS_TEXTE, visible=bool(ue)),
                    ft.Text(definition, size=12, selectable=True),
                ], spacing=3),
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
                border_radius=10, padding=ft.Padding(12, 8, 12, 8)))
        liste_glossaire.controls = cartes or [ft.Text(
            "Aucune entrée. Génére des fiches ou complète depuis Wikipédia.",
            size=12, color=theme.GRIS_TEXTE)]

    def rafraichir_glossaire():
        maj_liste_glossaire()
        page.update()

    carte_glossaire = ft.Container(
        content=ft.Column([
            ft.Row([
                ft.Text("Glossaire appris (Encyclo)", size=15,
                        weight=ft.FontWeight.BOLD, expand=True),
                ft.IconButton(icon=ft.Icons.REFRESH,
                              tooltip="Actualiser",
                              on_click=lambda e: rafraichir_glossaire()),
            ]),
            stats,
            f_filtre,
            ft.Divider(),
            liste_glossaire,
        ], spacing=10, expand=True),
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW, border_radius=12,
        padding=16, shadow=theme.OMBRE_CARTE, expand=True)

    # rafraîchit au premier affichage
    rafraichir_glossaire()

    vue = ft.ResponsiveRow([
        ft.Container(content=carte_recherche, col={"xs": 10, "md": 4}),
        ft.Container(content=carte_glossaire, col={"xs": 10, "md": 6}),
    ], columns=10, spacing=14, expand=True,
       vertical_alignment=ft.CrossAxisAlignment.START)
    return vue, rafraichir_glossaire
