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


def _champ_edition(valeur, on_change, couleur=theme.ENCRE, taille=13,
                   multiline=False, gras=False):
    """Champ discret qui se confond avec le texte du papier."""
    return ft.TextField(
        value=valeur or "", on_change=on_change,
        multiline=multiline, min_lines=1 if multiline else None,
        max_lines=4 if multiline else None,
        border=ft.NoInputBorder(), dense=True, content_padding=0,
        filled=False, color=couleur, text_size=taille,
        text_style=(ft.TextStyle(weight=ft.FontWeight.BOLD) if gras else None),
        cursor_color=theme.ACCENT, expand=True)


def _ecrire_cellule(sec, i, j, valeur):
    """Écrit une cellule en tolérant les lignes JSON irrégulières."""
    ligne = sec["lignes"][i]
    if not isinstance(ligne, list):
        ligne = list(ligne) if isinstance(ligne, tuple) else [ligne]
        sec["lignes"][i] = ligne
    while len(ligne) <= j:
        ligne.append("")
    ligne[j] = valeur


def _ecrire_item(sec, i, valeur):
    """Met à jour un item de liste, dict ou chaîne."""
    courant = sec["items"][i]
    if isinstance(courant, dict):
        if " : " in valeur:
            terme, detail = valeur.split(" : ", 1)
            courant["terme"] = terme
            courant["detail"] = detail
        else:
            courant["terme"] = valeur
            courant["detail"] = ""
    else:
        sec["items"][i] = valeur


# ------------------------------------------------------------ sections
def bandeau_section(numero: int | None, titre: str | None,
                    sous_titre: str | None, couleur: str,
                    on_edit=None, sec: dict | None = None) -> ft.Control:
    """Le bandeau de section coloré, identique au modèle Word."""
    ligne = ft.Row(spacing=8)
    if numero:
        ligne.controls.append(ft.Container(
            content=ft.Text(str(numero), weight=ft.FontWeight.BOLD,
                            color=theme.texte_sur(couleur[3:]) if couleur.startswith("#FF") else theme.texte_sur(couleur)),
            bgcolor=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
            border_radius=6, padding=ft.Padding(8, 2, 8, 2)))
    editable = on_edit is not None and sec is not None
    if editable:
        def changer_titre(e):
            sec["titre"] = e.control.value
            on_edit()
        ligne.controls.append(_champ_edition(
            titre or "", changer_titre, couleur=ft.Colors.WHITE,
            taille=14, gras=True))
    elif titre:
        ligne.controls.append(ft.Text(
            titre, weight=ft.FontWeight.BOLD, size=14,
            color=ft.Colors.WHITE if couleur.startswith("#FF") and
            theme.texte_sur(couleur[3:]) == "#FFFFFFFF" else ft.Colors.WHITE))
    if not titre and not numero and not editable:
        return ft.Container()
    tete = ft.Container(
        content=ligne, bgcolor=couleur,
        border_radius=ft.BorderRadius(8, 8, 0, 0),
        padding=ft.Padding(12, 6, 12, 6))
    pied = None
    if sous_titre or editable:
        if editable:
            def changer_sous_titre(e):
                sec["sous_titre"] = e.control.value
                on_edit()
            contenu_sous_titre = _champ_edition(
                sous_titre or "", changer_sous_titre,
                couleur=theme.GRIS_TEXTE, taille=11)
        else:
            contenu_sous_titre = ft.Text(sous_titre, italic=True, size=11,
                                         color=theme.GRIS_TEXTE)
        pied = ft.Container(
            content=contenu_sous_titre,
            bgcolor=theme.GRIS_LIGNE,
            border_radius=ft.BorderRadius(0, 0, 8, 8),
            padding=ft.Padding(12, 3, 12, 3))
    return ft.Column([tete] + ([pied] if pied else []), spacing=0)


def corps_liste(sec: dict, couleur: str, on_edit=None) -> ft.Control:
    items = []
    for i, it in enumerate(sec.get("items", [])):
        if isinstance(it, dict):
            terme = it.get("terme", "")
            detail = it.get("detail", "")
            texte = terme + (f" : {detail}" if detail.strip() else "")
            if on_edit:
                def changer(e, i=i):
                    _ecrire_item(sec, i, e.control.value)
                    on_edit()
                contenu = _champ_edition(texte, changer)
            else:
                contenu = _texte_riche(texte, gras=terme)
        else:
            if on_edit:
                def changer_texte(e, i=i):
                    sec["items"][i] = e.control.value
                    on_edit()
                contenu = _champ_edition(str(it), changer_texte)
            else:
                contenu = ft.Text(str(it), size=13, color=theme.ENCRE,
                                  expand=True)
        ligne = ft.Row(spacing=6, expand=True,
                       controls=[_cercle(couleur), contenu])
        items.append(ligne)
    return ft.Column(items, spacing=4) if items else ft.Container()


def corps_table(sec: dict, couleur: str, on_edit=None) -> ft.Control:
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
    for i, l in enumerate(sec.get("lignes", [])):
        # Flet exige autant de DataCells visibles que de DataColumns :
        # on complète les lignes courtes et on tronque les lignes longues
        # (les données extraites ou fusionnées peuvent être irrégulières).
        if not isinstance(l, (list, tuple)):
            l = [l]
        cellules = [cellule_texte(c) for c in l[:n]]
        cellules += [""] * (n - len(cellules))
        if not any(c.strip() for c in cellules):
            continue          # ligne entièrement vide : résidu à masquer
        controles = []
        for j, c in enumerate(cellules):
            if on_edit:
                def changer(e, i=i, j=j):
                    _ecrire_cellule(sec, i, j, e.control.value)
                    on_edit()
                controle = _champ_edition(
                    c, changer, taille=12, multiline=(j > 0))
            else:
                controle = ft.Text(c, size=12, color=theme.ENCRE,
                                   selectable=True)
            controles.append(ft.DataCell(controle))
        lignes.append(ft.DataRow(cells=controles))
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


def corps_texte(sec: dict, on_edit=None) -> ft.Control:
    paragraphes = []
    for i, p in enumerate(sec.get("paragraphes", [])):
        if on_edit:
            def changer(e, i=i):
                sec["paragraphes"][i] = e.control.value
                on_edit()
            paragraphes.append(_champ_edition(
                str(p), changer, multiline=True))
        else:
            paragraphes.append(ft.Text(str(p), size=13, color=theme.ENCRE,
                                       selectable=True))
    return ft.Column(paragraphes, spacing=4)


def corps_attention(sec: dict, on_edit=None) -> ft.Control:
    if on_edit:
        def changer(e):
            sec["texte"] = e.control.value
            on_edit()
        contenu = _champ_edition(
            sec.get("texte", ""), changer, couleur=theme.ATTENTION,
            taille=12, multiline=True)
    else:
        contenu = ft.Text(sec.get("texte", ""), italic=True, size=12,
                          color=theme.ATTENTION, expand=True)
    return ft.Container(
        content=ft.Row([ft.Text("⚠", size=16, color=theme.ATTENTION),
                        contenu],
                       spacing=8),
        border=theme.bordure(1.5, theme.ATTENTION),
        border_radius=8, padding=10)


def section(sec: dict, on_edit=None) -> ft.Control:
    """Une section complète : bandeau + corps, carte blanche."""
    couleur = theme.hexc(theme.couleur_section(sec))
    bande = bandeau_section(sec.get("numero"), sec.get("titre"),
                            sec.get("sous_titre"), couleur,
                            on_edit=on_edit, sec=sec)
    t = sec.get("type", "texte")
    if t == "liste":
        corps = corps_liste(sec, couleur, on_edit)
    elif t == "table":
        corps = corps_table(sec, couleur, on_edit)
    elif t == "attention":
        corps = corps_attention(sec, on_edit)
    else:
        corps = corps_texte(sec, on_edit)
    return ft.Container(
        content=ft.Column([bande, ft.Container(corps,
                                               padding=ft.Padding(14, 12, 14, 12))],
                          spacing=0),
        bgcolor=theme.CARTE, border_radius=10,
        shadow=theme.OMBRE_CARTE)


# ------------------------------------------------------------ fiche entière
def entete_fiche(data: dict, on_edit=None) -> ft.Control:
    """Bandeau de titre en dégradé + accent + encadré méta (comme le .docx)."""
    editable = on_edit is not None
    if editable:
        def changer_titre(e):
            data["titre"] = e.control.value
            on_edit()

        def changer_sous_titre(e):
            data["sous_titre"] = e.control.value
            on_edit()

        def changer_ue(e):
            data["ue"] = e.control.value
            on_edit()

        contenus_tete = [
            _champ_edition(data.get("titre") or "", changer_titre,
                           couleur=ft.Colors.WHITE, taille=18, gras=True),
            _champ_edition(data.get("sous_titre") or "", changer_sous_titre,
                           couleur="#FFD9E2EC", taille=12),
            _champ_edition(data.get("ue") or "", changer_ue,
                           couleur="#FFD9E2EC", taille=11),
        ]
    else:
        contenus_tete = [ft.Text(
            data.get("titre") or "Titre de la fiche",
            size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)]
        if data.get("sous_titre"):
            contenus_tete.append(ft.Text(
                data["sous_titre"], italic=True, size=12, color="#FFD9E2EC"))
        if data.get("ue"):
            contenus_tete.append(ft.Text(
                f"UE : {data['ue']}", size=11, color="#FFD9E2EC"))

    bandeau = ft.Container(
        gradient=theme.dégradé_entete(),
        border_radius=12, padding=ft.Padding(18, 14, 18, 14),
        shadow=theme.OMBRE_CARTE,
        content=ft.Column(contenus_tete, spacing=3))
    accent = ft.Container(
        width=52, height=3, border_radius=2,
        bgcolor=theme.hexc(theme.TEAL), margin=ft.Margin(2, 8, 0, 0))
    meta = data.get("meta") or {}
    encadre = None
    if meta or editable:
        if editable:
            elements = list(meta.items()) or [("N° CM / Séance", "")]
            lignes_meta = []
            for k, v in elements:
                def changer_meta(e, k=k):
                    data.setdefault("meta", {})[k] = e.control.value
                    on_edit()
                lignes_meta.append(ft.Row([
                    ft.Text(f"{k} :", weight=ft.FontWeight.BOLD,
                            size=11, color=theme.ENCRE),
                    _champ_edition(str(v) if v is not None else "",
                                   changer_meta, couleur=theme.GRIS_TEXTE,
                                   taille=11),
                ], spacing=6, vertical_alignment=ft.CrossAxisAlignment.START))
            contenu_meta = ft.Column(lignes_meta, spacing=3)
        else:
            contenu_meta = ft.Column(
                [ft.Row([ft.Text(f"{k} :", weight=ft.FontWeight.BOLD,
                                 size=11, color=theme.ENCRE),
                         ft.Text(str(v), size=11, color=theme.GRIS_TEXTE,
                                 expand=True)], spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.START)
                 for k, v in meta.items()], spacing=3)
        encadre = ft.Container(
            bgcolor="#FFEAF0F7", border_radius=10, padding=12,
            content=contenu_meta)
    return ft.Column([bandeau, accent] + ([encadre] if encadre else []),
                     spacing=6)


def reordonner_sections(data: dict, face: str, ancien, nouveau) -> bool:
    """Déplace une section dans une face et renumérote la fiche."""
    if face not in ("recto", "verso") \
            or not isinstance(ancien, int) or not isinstance(nouveau, int):
        return False
    sections = data.setdefault(face, [])
    if not (0 <= ancien < len(sections)
            and 0 <= nouveau <= len(sections)) or ancien == nouveau:
        return False
    section_deplacee = sections.pop(ancien)
    sections.insert(nouveau, section_deplacee)
    for i, sec in enumerate(sections, 1):
        sec["numero"] = i
        sec["face"] = face
    return True


def deplacer_section(data: dict, face_source: str, index_source: int,
                     face_cible: str, index_cible: int) -> bool:
    """Déplace une section entre les faces ou dans une même face."""
    if face_source not in ("recto", "verso") \
            or face_cible not in ("recto", "verso") \
            or not isinstance(index_source, int) \
            or not isinstance(index_cible, int):
        return False
    if face_source == face_cible:
        return reordonner_sections(
            data, face_source, index_source, index_cible)
    source = data.setdefault(face_source, [])
    cible = data.setdefault(face_cible, [])
    if not (0 <= index_source < len(source)
            and 0 <= index_cible <= len(cible)):
        return False
    sec = source.pop(index_source)
    sec["face"] = face_cible
    cible.insert(index_cible, sec)
    for face in ("recto", "verso"):
        for i, s in enumerate(data.get(face, []), 1):
            s["numero"] = i
            s["face"] = face
    return True


def apercu_fiche(data: dict, on_edit=None, on_reorder=None) -> ft.Control:
    """La fiche complète : recto | verso côte à côte (comme le A4 paysage)."""
    def face(nom, cle, sections):
        pastille = ft.Container(
            content=ft.Text(nom.upper(), size=10,
                            weight=ft.FontWeight.BOLD, color=theme.hexc(theme.BLEU)),
            bgcolor="#FFE8ECFD", border_radius=99,
            padding=ft.Padding(10, 3, 10, 3))
        if not on_reorder:
            return ft.Column(
                [pastille] + [section(s, on_edit) for s in sections],
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

        def deposer(e, cle_cible, index_cible):
            source = getattr(e, "src", None)
            info = getattr(source, "data", None) or {}
            if deplacer_section(data, info.get("face"), info.get("index"),
                                cle_cible, index_cible):
                on_reorder()

        cartes = []
        for i, s in enumerate(sections):
            handle = ft.Draggable(
                content=ft.Icon(ft.Icons.DRAG_HANDLE, size=18,
                                color=theme.MUTED),
                group="sections", data={"face": cle, "index": i},
                tooltip="Glisser pour réorganiser ou changer de face")
            carte = ft.Column([
                ft.Row([handle], alignment=ft.MainAxisAlignment.END),
                section(s, on_edit),
            ], spacing=0)
            cartes.append(ft.DragTarget(
                content=carte, group="sections",
                data={"face": cle, "index": i},
                on_accept=lambda e, cle=cle, i=i: deposer(e, cle, i)))
        zone_fin = ft.DragTarget(
            content=ft.Container(
                height=36 if not sections else 12,
                alignment=ft.Alignment.CENTER,
                content=(ft.Text("Déposer ici", size=11, color=theme.MUTED)
                         if not sections else ft.Container())),
            group="sections", data={"face": cle, "index": len(sections)},
            tooltip="Déposer pour ajouter à la fin",
            on_accept=lambda e, cle=cle: deposer(e, cle, len(sections)))
        return ft.Column([pastille] + cartes + [zone_fin],
                         spacing=10,
                         horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    return ft.Column([
        entete_fiche(data, on_edit),
        ft.Row([
            ft.Container(content=face("Recto", "recto", data.get("recto", [])),
                         expand=True),
            ft.VerticalDivider(width=1, color=theme.GRIS_LIGNE),
            ft.Container(content=face("Verso", "verso", data.get("verso", [])),
                         expand=True),
        ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.START),
    ], spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
