# -*- coding: utf-8 -*-
"""
Aperçu live d'une fiche : JSON de fiche → widgets Flet.

Reproduit fidèlement le rendu du .docx (bandeaux numérotés colorés,
tableaux, bloc « attention ») en utilisant la MÊME palette que
generateur_docx.py — l'aperçu ne peut jamais diverger du rendu Word.
"""
import flet as ft

from . import theme


# ---------------------------------------------------------------- helpers
def _cercle(couleur: str, taille=8) -> ft.Container:
    return ft.Container(width=taille, height=taille, border_radius=99,
                        bgcolor=couleur, margin=ft.Margin(0, 6, 0, 0))


def _texte_riche(texte: str, gras: str | None = None,
                 couleur: str | None = None) -> ft.Text:
    """« Terme : détail » avec le terme en gras (comme dans le .docx)."""
    couleur = couleur or theme.ENCRE
    spans = []
    if gras and texte.lower().startswith(gras.lower()):
        spans.append(ft.TextSpan(
            gras, ft.TextStyle(weight=ft.FontWeight.BOLD, color=couleur)))
        reste = texte[len(gras):]
        if reste:
            spans.append(ft.TextSpan(reste, ft.TextStyle(color=couleur)))
        return ft.Text(spans=spans, color=couleur, size=13,
                       selectable=True)
    return ft.Text(texte, color=couleur, size=13, selectable=True)


# ------------------------------------------------------------ sections
def bandeau_section(numero: int | None, titre: str | None,
                    sous_titre: str | None, couleur: str) -> ft.Control:
    """Le bandeau de section coloré, identique au modèle Word."""
    ligne = ft.Row(spacing=8)
    if numero:
        ligne.controls.append(ft.Container(
            content=ft.Text(str(numero), weight=ft.FontWeight.BOLD,
                            color=theme.texte_sur(couleur[3:]) if couleur.startswith("#FF") else theme.texte_sur(couleur)),
            bgcolor=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
            border_radius=6, padding=ft.Padding(8, 2, 8, 2)))
    if titre:
        ligne.controls.append(ft.Text(
            titre, weight=ft.FontWeight.BOLD, size=14,
            color=ft.Colors.WHITE if couleur.startswith("#FF") and
            theme.texte_sur(couleur[3:]) == "#FFFFFFFF" else ft.Colors.WHITE))
    if not titre and not numero:
        return ft.Container()
    tete = ft.Container(
        content=ligne, bgcolor=couleur,
        border_radius=ft.BorderRadius(8, 8, 0, 0),
        padding=ft.Padding(12, 6, 12, 6))
    pied = None
    if sous_titre:
        pied = ft.Container(
            content=ft.Text(sous_titre, italic=True, size=11,
                            color=theme.GRIS_TEXTE),
            bgcolor=theme.GRIS_LIGNE,
            border_radius=ft.BorderRadius(0, 0, 8, 8),
            padding=ft.Padding(12, 3, 12, 3))
    return ft.Column([tete] + ([pied] if pied else []), spacing=0)


def corps_liste(sec: dict, couleur: str) -> ft.Control:
    items = []
    for it in sec.get("items", []):
        if isinstance(it, dict):
            terme = it.get("terme", "")
            detail = it.get("detail", "")
            texte = terme + (f" : {detail}" if detail.strip() else "")
            ligne = ft.Row(spacing=6, expand=True,
                           controls=[_cercle(couleur),
                                     _texte_riche(texte, gras=terme)])
        else:
            ligne = ft.Row(spacing=6, expand=True,
                           controls=[_cercle(couleur),
                                     ft.Text(str(it), size=13,
                                             color=theme.ENCRE,
                                             expand=True)])
        items.append(ligne)
    return ft.Column(items, spacing=4) if items else ft.Container()


def corps_table(sec: dict, couleur: str) -> ft.Control:
    colonnes = sec.get("colonnes", [])
    if not colonnes:
        return ft.Container()
    n = len(colonnes)

    def cellule_texte(c):
        return "" if c is None else str(c)

    # L'en-tête est porté par les DataColumn (texte blanc sur la ligne de
    # titre colorée) : ne pas ajouter de DataRow d'en-tête, qui serait
    # invisible (texte blanc sur fond blanc) et ressemblerait à une
    # première ligne vide.
    lignes = []
    for l in sec.get("lignes", []):
        # Flet exige autant de DataCells visibles que de DataColumns :
        # on complète les lignes courtes et on tronque les lignes longues
        # (les données extraites ou fusionnées peuvent être irrégulières).
        if not isinstance(l, (list, tuple)):
            l = [l]
        cellules = [cellule_texte(c) for c in l[:n]]
        cellules += [""] * (n - len(cellules))
        if not any(c.strip() for c in cellules):
            continue          # ligne entièrement vide : résidu à masquer
        lignes.append(ft.DataRow(cells=[
            ft.DataCell(ft.Text(c, size=12, color=theme.ENCRE,
                                selectable=True))
            for c in cellules]))
    t = ft.DataTable(
        columns=[ft.DataColumn(ft.Text(
            cellule_texte(c), weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE, size=12)) for c in colonnes],
        rows=lignes,
        heading_row_color=couleur,
        heading_row_height=34,
        data_row_min_height=30, data_row_max_height=64,
        border=theme.bordure(1, theme.GRIS_LIGNE),
        border_radius=8)
    retour = ft.Container(content=t,
                          border_radius=8,
                          clip_behavior=ft.ClipBehavior.ANTI_ALIAS)
    if sec.get("note"):
        retour = ft.Column([
            retour,
            ft.Text(sec["note"], italic=True, size=11,
                    color=theme.GRIS_TEXTE)], spacing=3)
    return retour


def corps_texte(sec: dict) -> ft.Control:
    return ft.Column([ft.Text(str(p), size=13, color=theme.ENCRE,
                              selectable=True)
                      for p in sec.get("paragraphes", [])], spacing=4)


def corps_attention(sec: dict) -> ft.Control:
    return ft.Container(
        content=ft.Row([ft.Text("⚠", size=16, color=theme.ATTENTION),
                        ft.Text(sec.get("texte", ""), italic=True, size=12,
                                color=theme.ATTENTION, expand=True)],
                       spacing=8),
        border=theme.bordure(1.5, theme.ATTENTION),
        border_radius=8, padding=10)


def section(sec: dict) -> ft.Control:
    """Une section complète : bandeau + corps, carte blanche."""
    couleur = theme.hexc(theme.couleur_section(sec))
    bande = bandeau_section(sec.get("numero"), sec.get("titre"),
                            sec.get("sous_titre"), couleur)
    t = sec.get("type", "texte")
    if t == "liste":
        corps = corps_liste(sec, couleur)
    elif t == "table":
        corps = corps_table(sec, couleur)
    elif t == "attention":
        corps = corps_attention(sec)
    else:
        corps = corps_texte(sec)
    return ft.Container(
        content=ft.Column([bande, ft.Container(corps,
                                               padding=ft.Padding(14, 12, 14, 12))],
                          spacing=0),
        bgcolor=theme.CARTE, border_radius=10,
        shadow=theme.OMBRE_CARTE)


# ------------------------------------------------------------ fiche entière
def entete_fiche(data: dict) -> ft.Control:
    """Bandeau de titre en dégradé + accent + encadré méta (comme le .docx)."""
    bandeau = ft.Container(
        gradient=theme.dégradé_entete(),
        border_radius=12, padding=ft.Padding(18, 14, 18, 14),
        shadow=theme.OMBRE_CARTE,
        content=ft.Column([
            ft.Text(data.get("titre") or "Titre de la fiche",
                    size=18, weight=ft.FontWeight.BOLD,
                    color=ft.Colors.WHITE),
            *( [ft.Text(data["sous_titre"], italic=True, size=12,
                        color="#FFD9E2EC")] if data.get("sous_titre") else [] ),
            *( [ft.Text(f"UE : {data['ue']}", size=11, color="#FFD9E2EC")]
               if data.get("ue") else [] ),
        ], spacing=3))
    accent = ft.Container(
        width=52, height=3, border_radius=2,
        bgcolor=theme.hexc(theme.TEAL), margin=ft.Margin(2, 8, 0, 0))
    meta = data.get("meta") or {}
    encadre = None
    if meta:
        encadre = ft.Container(
            bgcolor="#FFEAF0F7", border_radius=10, padding=12,
            content=ft.Column(
                [ft.Row([ft.Text(f"{k} :", weight=ft.FontWeight.BOLD,
                                 size=11, color=theme.ENCRE),
                         ft.Text(str(v), size=11, color=theme.GRIS_TEXTE,
                                 expand=True)], spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.START)
                 for k, v in meta.items()], spacing=3))
    return ft.Column([bandeau, accent] + ([encadre] if encadre else []),
                     spacing=6)


def apercu_fiche(data: dict) -> ft.Control:
    """La fiche complète : recto | verso côte à côte (comme le A4 paysage)."""
    def face(nom, sections):
        pastille = ft.Container(
            content=ft.Text(nom.upper(), size=10,
                            weight=ft.FontWeight.BOLD, color=theme.hexc(theme.BLEU)),
            bgcolor="#FFE8ECFD", border_radius=99,
            padding=ft.Padding(10, 3, 10, 3))
        col = [pastille]
        col += [section(s) for s in sections]
        return ft.Column(col, spacing=10, expand=True,
                         scroll=ft.ScrollMode.AUTO)

    return ft.Column([
        entete_fiche(data),
        ft.Row([face("Recto", data.get("recto", [])),
                ft.VerticalDivider(width=1, color=theme.GRIS_LIGNE),
                face("Verso", data.get("verso", []))],
               spacing=10, expand=True,
               vertical_alignment=ft.CrossAxisAlignment.START),
    ], spacing=10, expand=True)
