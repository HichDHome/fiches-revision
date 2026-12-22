# -*- coding: utf-8 -*-
"""
Générateur de fiches de révision A5 recto/verso au format .docx (modifiable dans Word).

Usage :
    python generateur_docx.py ma_fiche.json -o ma_fiche.docx
    python generateur_docx.py ma_fiche.json -o ma_fiche.docx --police 7.5

Principe :
    - 1 page Word A4 paysage = 2 faces A5 côte à côte (recto | verso) ;
    - le preset « Mise en page » limite au mieux le contenu à 2 faces A5,
      fige les tableaux et empêche la coupure de leurs lignes ;
    - impression Word : A4 paysage, 2 pages A5 par feuille.
"""

import argparse
import json
import sys

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

# ----------------------------------------------------------------------------
# Palette — déduite du modèle CM2 Psychopatho (PDF original)
# ----------------------------------------------------------------------------
TITRE_INK = "142640"      # titre principal (bleu nuit, sur fond blanc)
TEXTE = "212121"          # texte courant
META_BG = "E8EFF5"        # étiquettes de l'encadré méta (gris-bleu clair)
GRID = "B5B5B5"           # grille fine des tableaux
GRIS_ITAL = "6E6E6E"      # sous-titres italic hors bandeau, notes
BAND_SUB = "D9E2EC"       # sous-titre italic dans les bandeaux colorés
ATTN_C = "C01E2D"         # « Attention particulière » (rouge)

# Code couleur des sections, par numéro (extrait du modèle) :
COULEURS_SECTIONS = {
    1: "7B4A21",   # concepts et notions clés   — brun
    2: "C01E2D",   # définitions                — rouge
    3: "2E7D32",   # auteurs & figures          — vert
    4: "1F6FCB",   # dates importantes          — bleu
    5: "1F6FCB",   # schémas (processus)        — bleu
    6: "711CA8",   # schémas (étapes)           — violet
    7: "C01E2D",   # structure / étude de cas   — rouge
    8: "E86A17",   # précautions & pièges       — orange
}
COULEUR_DEFAUT = "1F3A5F"  # section sans numéro connu


def couleur_section(sec):
    """Couleur d'une section : clé « couleur » du JSON, sinon le code du
    modèle par numéro."""
    c = sec.get("couleur")
    if c:
        return str(c).lstrip("#").upper()
    return COULEURS_SECTIONS.get(sec.get("numero"), COULEUR_DEFAUT)

A5_W, A5_H = Cm(14.8), Cm(21.0)
A4L_W, A4L_H = Cm(29.7), Cm(21.0)   # A4 paysage : 2 colonnes A5
FS = 7.5  # taille de base, ajustée par generate()
MARGIN = Cm(1.0)
STRICT_LAYOUT = False
DENSITE_MAX_2_A5 = 6000  # calibration approximative pour 2 faces A5
MISE_EN_PAGE_DEFAUT = {
    "format": "A4_paysage_2_A5",
    "max_pages_a5": 2,
    "lignes_tableau_non_scindees": True,
    "alignement_strict": True,
}


# ----------------------------------------------------------------------------
# Helpers bas niveau
# ----------------------------------------------------------------------------
def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)


def cell_borders(cell, color=GRID, sz=4, sides=("top", "bottom", "left", "right")):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for side in sides:
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:color"), color)
        borders.append(el)
    tcPr.append(borders)


def no_table_borders(table):
    tbl = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "none")
        borders.append(el)
    tbl.append(borders)


def set_cell_margins(table, top=22, bottom=22, left=55, right=55):
    tblPr = table._tbl.tblPr
    m = OxmlElement("w:tblCellMar")
    for name, val in (("top", top), ("left", left), ("bottom", bottom),
                      ("right", right)):
        el = OxmlElement(f"w:{name}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        m.append(el)
    tblPr.append(m)


def fixer_table(table):
    """Applique le preset : largeur fixe, alignement et lignes non coupées."""
    if not STRICT_LAYOUT:
        return
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    tblPr = table._tbl.tblPr
    layout = tblPr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tblPr.append(layout)
    layout.set(qn("w:type"), "fixed")
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))


def para(cell_or_doc, text, size, bold=False, color=None, align=None,
         space_after=2, italic=False, first=False):
    if hasattr(cell_or_doc, "paragraphs"):
        # « first » réutilise le premier paragraphe existant (cellules) ;
        # sur un document vide (ou s'il n'y en a pas), on en ajoute un.
        if first and cell_or_doc.paragraphs:
            p = cell_or_doc.paragraphs[0]
        else:
            p = cell_or_doc.add_paragraph()
    else:
        p = cell_or_doc.add_paragraph()
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    if align:
        p.alignment = align
    elif STRICT_LAYOUT:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 0.97
    return p


# ----------------------------------------------------------------------------
# Blocs de fiche
# ----------------------------------------------------------------------------
def header_band(doc, titre, sous_titre, width_cm, new_page=False):
    """Titre du cours : bleu nuit sur fond blanc (pas de bandeau, modèle)."""
    para(doc, titre, FS + 4.5, bold=True, color=TITRE_INK,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=1)
    if sous_titre:
        para(doc, sous_titre, FS + 2, bold=True, color=TITRE_INK,
             align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    spacer(doc, 2)


def meta_block(doc, meta, width_cm):
    t = doc.add_table(rows=len(meta), cols=2)
    t.autofit = False
    w1, w2 = Cm(width_cm * 0.24), Cm(width_cm * 0.76)
    for i, (k, v) in enumerate(meta.items()):
        ck, cv = t.rows[i].cells
        ck.width, cv.width = w1, w2
        shade(ck, META_BG)          # étiquette gris-bleu clair, valeur blanche
        para(ck, k, FS, bold=True, first=True)
        para(cv, v, FS, first=True)
        for c in (ck, cv):
            cell_borders(c, sz=2)
    set_cell_margins(t)
    fixer_table(t)
    spacer(doc, 2.5)


def section_header(doc, num, titre, sous_titre, width_cm, couleur):
    t = doc.add_table(rows=1, cols=2)
    t.autofit = False
    w1, w2 = Cm(width_cm * 0.62), Cm(width_cm * 0.38)
    c1, c2 = t.rows[0].cells
    c1.width, c2.width = w1, w2
    shade(c1, couleur); shade(c2, couleur)
    para(c1, f"{num}. {titre.upper()}", FS + 1, bold=True, color="FFFFFF",
         first=True)
    if sous_titre:
        para(c2, sous_titre, FS - 1, color=BAND_SUB, italic=True,
             align=WD_ALIGN_PARAGRAPH.RIGHT, first=True)
    set_cell_margins(t)
    fixer_table(t)
    spacer(doc, 1.5)


def spacer(doc, pts, page_break=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(pts)
    if page_break:
        p.paragraph_format.page_break_before = True
    r = p.add_run("")
    r.font.size = Pt(1)
    if pts == 0:
        p.paragraph_format.line_spacing = Pt(1)  # hauteur exacte 1pt


def build_section(doc, sec, width_cm, base_fs):
    couleur = couleur_section(sec)
    section_header(doc, sec.get("numero", "?"), sec.get("titre", ""),
                   sec.get("sous_titre", ""), width_cm, couleur)
    kind = sec.get("type", "liste")

    if kind == "liste":
        for item in sec.get("items", []):
            if isinstance(item, dict):
                p = para(doc, "", base_fs, space_after=1.5)
                r = p.add_run(f"• {item['terme']} : ")
                r.font.size, r.font.bold = Pt(base_fs), True
                r.font.color.rgb = RGBColor.from_string(couleur)
                r2 = p.add_run(item["detail"])
                r2.font.size = Pt(base_fs)
                r2.font.color.rgb = RGBColor.from_string(couleur)
            else:
                p = para(doc, f"•  {item}", base_fs, space_after=0.5,
                         color=couleur)
            p.paragraph_format.left_indent = Cm(0.35)
            p.paragraph_format.first_line_indent = Cm(-0.35)

    elif kind == "table":
        cols = sec.get("colonnes", [])
        rows = sec.get("lignes", [])
        n = len(rows[0]) if rows else len(cols)
        fracs = sec.get("largeurs")
        if fracs and len(fracs) == n:
            widths = [width_cm * f for f in fracs]
        else:
            first = 0.28 if n == 2 else 0.22
            widths = [width_cm * first] + \
                     [width_cm * (1 - first) / (n - 1)] * (n - 1)
        n_rows = len(rows) + (1 if cols else 0)
        t = doc.add_table(rows=n_rows, cols=n)
        t.autofit = False
        offset = 0
        if cols:
            for j, c in enumerate(cols):
                cell = t.rows[0].cells[j]
                cell.width = Cm(widths[j])
                shade(cell, couleur)     # en-tête = couleur de la section
                para(cell, c, base_fs - 0.5, bold=True, color="FFFFFF",
                     first=True)
                cell_borders(cell, sz=4)
            offset = 1
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = t.rows[i + offset].cells[j]
                cell.width = Cm(widths[j])
                para(cell, str(val), base_fs - 0.5, first=True,
                     color=TEXTE)
                cell_borders(cell, sz=4)
        set_cell_margins(t, top=10, bottom=10, left=45, right=45)
        fixer_table(t)
        if sec.get("note"):
            p = para(doc, sec["note"], base_fs - 0.5, italic=True,
                     color=GRIS_ITAL, space_after=1)

    elif kind == "texte":
        for ptxt in sec.get("paragraphes", []):
            para(doc, ptxt, base_fs)

    spacer(doc, 1.5)


def attention_block(doc, texte, width_cm):
    """« Attention particulière » : triangle + titre rouge, corps italique
    (pas d'encadré, comme le modèle)."""
    para(doc, "▲  ATTENTION PARTICULIÈRE", FS + 0.5, bold=True,
         color=ATTN_C, space_after=1)
    p = para(doc, texte, FS - 1, italic=True, color=TEXTE)
    p.paragraph_format.left_indent = Cm(0.5)


# ----------------------------------------------------------------------------
# Document
# ----------------------------------------------------------------------------
def _memoire():
    try:
        import memoire
        return memoire
    except Exception:
        return None


def generate(data, out_path, base_fs=None):
    global FS, STRICT_LAYOUT
    preset = data.get("mise_en_page") or {}
    STRICT_LAYOUT = bool(preset.get("alignement_strict")
                         or preset.get("lignes_tableau_non_scindees"))
    # --- apprentissage : suggestion de police d'après les fiches passées ---
    if base_fs is None:
        mem = _memoire()
        sug = mem.suggere_police(data) if mem else None
        base_fs = sug or 6.5
        if sug:
            print(f"Mémoire : police suggérée {sug} (fiches similaires)")
        else:
            print("Police par défaut : 6.5 (pas encore d'historique)")
    if preset.get("max_pages_a5") == 2:
        try:
            mem = _memoire()
            densite = mem.densite_fiche(data) if mem else 0
            if densite > DENSITE_MAX_2_A5:
                base_fs = max(5.5, base_fs * DENSITE_MAX_2_A5 / densite)
                print(f"⚠ Contenu dense pour 2 A5 : police réduite à "
                      f"{base_fs:.1f}.")
                if densite > DENSITE_MAX_2_A5 * 1.25:
                    print("⚠ Le contenu peut encore déborder : raccourcis "
                          "le texte si nécessaire.")
        except Exception:
            pass
    FS = base_fs
    doc = Document()

    # Style Normal
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(base_fs)
    style.paragraph_format.space_after = Pt(2)
    style.paragraph_format.line_spacing = 1.0

    # Page A4 PAYSAGE : deux colonnes = recto (gauche) + verso (droite).
    # Chaque colonne fait la largeur d'un A5 : impression recto/verso
    # directe sur une feuille A4, sans mise en page supplémentaire.
    sec = doc.sections[0]
    sec.page_width, sec.page_height = A4L_W, A4L_H
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.left_margin = sec.right_margin = Cm(0.8)
    sec.top_margin, sec.bottom_margin = Cm(0.7), Cm(0.7)
    _sectPr = sec._sectPr
    _cols = _sectPr.find(qn('w:cols'))
    if _cols is None:
        _cols = OxmlElement('w:cols')
        _sectPr.append(_cols)
    _cols.set(qn('w:num'), '2')
    _cols.set(qn('w:space'), '425')   # ~0,75 cm entre les colonnes
    width_cm = 13.9  # largeur utile d'une colonne (= largeur A5 - marges)

    # ---- RECTO ----
    header_band(doc, data.get("titre", ""), data.get("sous_titre", ""),
                width_cm)
    if data.get("meta"):
        meta_block(doc, data["meta"], width_cm)
    for s in data.get("recto", []):
        build_section(doc, s, width_cm, base_fs)

    # ---- VERSO : saut de colonne (la 2e colonne du A4 paysage) ----
    saut = doc.add_paragraph()
    saut.paragraph_format.space_after = Pt(0)
    saut.add_run().add_break(WD_BREAK.COLUMN)
    header_band(doc, data.get("titre", "") + " — suite",
                data.get("sous_titre", ""), width_cm)
    for s in data.get("verso", []):
        if s.get("type") == "attention":
            spacer(doc, 3)
            attention_block(doc, s.get("texte", ""), width_cm)
        else:
            build_section(doc, s, width_cm, base_fs)

    # Paragraphe final minuscule (évite qu'un paragraphe vide déborde)
    spacer(doc, 0)

    doc.save(out_path)

    # --- apprentissage : enregistrer la fiche dans la mémoire ---
    mem = _memoire()
    if mem:
        try:
            appris = mem.enregistrer_fiche(data, out_path, FS)
            print(f"Mémoire : +{appris['nouveaux_termes']} termes, "
                  f"{appris['termes_confirmes']} confirmés")
            for terme, ancienne in appris["conflits"]:
                print(f"Mémoire : définition divergente pour « {terme} » "
                      f"(déjà connue : {ancienne[:60]}...)")
        except Exception as e:
            print(f"Mémoire : enregistrement impossible ({e})")
    print(f"OK : Fiche générée : {out_path}")
    print("  Impression Word : 2 pages par feuille (A4 paysage) + recto verso"
          "  -> fiches A5")


def main():
    ap = argparse.ArgumentParser(description="Fiches A5 recto/verso .docx")
    ap.add_argument("json", help="Fichier JSON décrivant la fiche")
    ap.add_argument("-o", "--output", default=None)
    ap.add_argument("--police", type=float, default=None,
                    help="Taille de police (défaut : suggérée par la mémoire)")
    args = ap.parse_args()

    with open(args.json, encoding="utf-8") as f:
        data = json.load(f)
    out = args.output or args.json.rsplit(".", 1)[0] + ".docx"
    try:
        generate(data, out, args.police)
    except Exception as e:
        print(f"ERREUR : Erreur : {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
