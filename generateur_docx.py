# -*- coding: utf-8 -*-
"""
Générateur de fiches de révision A5 recto/verso au format .docx (modifiable dans Word).

Usage :
    python generateur_docx.py ma_fiche.json -o ma_fiche.docx
    python generateur_docx.py ma_fiche.json -o ma_fiche.docx --police 7.5

Principe :
    - 1 page Word = 1 face de fiche (page 1 = recto, page 2 = verso)
    - pages A5 portrait (14,8 x 21 cm)
    - impression Word : "2 pages par feuille" sur A4 + "recto verso"
      (ou impression directe sur papier A5)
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
# Palette (modifiable ici)
# ----------------------------------------------------------------------------
BAND = "1F3A5F"       # bandeau de titre de section
BAND_SUB = "C9D3E0"   # sous-titre dans le bandeau
ACCENT = "8A1C1C"     # accents ("Attention", filets)
ROW_ALT = "EFF2F6"    # lignes alternées
META_BG = "F5F5F0"    # encadré méta
ATTN_BG = "FBEFEF"    # encadré attention
GRID = "9AA3AD"       # grille des tableaux

A5_W, A5_H = Cm(14.8), Cm(21.0)
FS = 7.5  # taille de base, ajustée par generate()
MARGIN = Cm(1.0)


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


def para(cell_or_doc, text, size, bold=False, color=None, align=None,
         space_after=2, italic=False, first=False):
    if hasattr(cell_or_doc, "paragraphs") and not first:
        p = cell_or_doc.add_paragraph()
    else:
        p = cell_or_doc.paragraphs[0] if hasattr(cell_or_doc, "paragraphs") \
            else cell_or_doc.add_paragraph()
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    if align:
        p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 0.97
    return p


# ----------------------------------------------------------------------------
# Blocs de fiche
# ----------------------------------------------------------------------------
def header_band(doc, titre, sous_titre, width_cm, new_page=False):
    t = doc.add_table(rows=1, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    t.columns[0].width = Cm(width_cm * 0.60)
    t.columns[1].width = Cm(width_cm * 0.40)
    c1, c2 = t.rows[0].cells
    c1.width, c2.width = Cm(width_cm * 0.60), Cm(width_cm * 0.40)
    shade(c1, BAND); shade(c2, BAND)
    para(c1, titre, FS + 3, bold=True, color="FFFFFF", first=True)
    if sous_titre:
        para(c2, sous_titre, FS, color=BAND_SUB, align=WD_ALIGN_PARAGRAPH.RIGHT,
             first=True)
    set_cell_margins(t)
    spacer(doc, 1.5)


def meta_block(doc, meta, width_cm):
    t = doc.add_table(rows=len(meta), cols=2)
    t.autofit = False
    w1, w2 = Cm(width_cm * 0.24), Cm(width_cm * 0.76)
    for i, (k, v) in enumerate(meta.items()):
        ck, cv = t.rows[i].cells
        ck.width, cv.width = w1, w2
        shade(ck, META_BG); shade(cv, META_BG)
        para(ck, k, FS, bold=True, first=True)
        para(cv, v, FS, first=True)
        for c in (ck, cv):
            cell_borders(c, sz=2)
    set_cell_margins(t)
    spacer(doc, 2.5)


def section_header(doc, num, titre, sous_titre, width_cm):
    t = doc.add_table(rows=1, cols=2)
    t.autofit = False
    w1, w2 = Cm(width_cm * 0.62), Cm(width_cm * 0.38)
    c1, c2 = t.rows[0].cells
    c1.width, c2.width = w1, w2
    shade(c1, BAND); shade(c2, BAND)
    para(c1, f"{num}. {titre.upper()}", FS + 1, bold=True, color="FFFFFF",
         first=True)
    if sous_titre:
        para(c2, sous_titre, FS - 1, color=BAND_SUB,
             align=WD_ALIGN_PARAGRAPH.RIGHT, first=True)
    set_cell_margins(t)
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
    section_header(doc, sec.get("numero", "?"), sec.get("titre", ""),
                   sec.get("sous_titre", ""), width_cm)
    kind = sec.get("type", "liste")

    if kind == "liste":
        for item in sec.get("items", []):
            if isinstance(item, dict):
                text = f"{item['terme']} : {item['detail']}"
                p = para(doc, "", base_fs, space_after=1.5)
                r = p.add_run(f"• {item['terme']} : ")
                r.font.size, r.font.bold = Pt(base_fs), True
                r2 = p.add_run(item["detail"])
                r2.font.size = Pt(base_fs)
            else:
                p = para(doc, f"•  {item}", base_fs, space_after=0.5)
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
                shade(cell, ROW_ALT)
                para(cell, c, base_fs - 0.5, bold=True, first=True)
                cell_borders(cell, sz=4)
            offset = 1
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = t.rows[i + offset].cells[j]
                cell.width = Cm(widths[j])
                if (i % 2) == 1:
                    shade(cell, ROW_ALT)
                para(cell, str(val), base_fs - 0.5, first=True)
                cell_borders(cell, sz=4)
        set_cell_margins(t, top=10, bottom=10, left=45, right=45)

    elif kind == "texte":
        for ptxt in sec.get("paragraphes", []):
            para(doc, ptxt, base_fs)

    spacer(doc, 1.5)


def attention_block(doc, texte, width_cm):
    t = doc.add_table(rows=1, cols=1)
    t.autofit = False
    cell = t.rows[0].cells[0]
    cell.width = Cm(width_cm)
    shade(cell, ATTN_BG)
    cell_borders(cell, color=ACCENT, sz=12)
    para(cell, "ATTENTION PARTICULIÈRE", FS + 0.5, bold=True, color=ACCENT,
         first=True)
    para(cell, texte, FS - 1)
    set_cell_margins(t, top=10, bottom=10, left=55, right=55)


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
    global FS
    # --- apprentissage : suggestion de police d'après les fiches passées ---
    if base_fs is None:
        mem = _memoire()
        sug = mem.suggere_police(data) if mem else None
        base_fs = sug or 6.5
        if sug:
            print(f"Mémoire : police suggérée {sug} (fiches similaires)")
        else:
            print("Police par défaut : 6.5 (pas encore d'historique)")
    FS = base_fs
    doc = Document()

    # Style Normal
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(base_fs)
    style.paragraph_format.space_after = Pt(2)
    style.paragraph_format.line_spacing = 1.0

    # Page A5 portrait, marges fines
    sec = doc.sections[0]
    sec.page_width, sec.page_height = A5_W, A5_H
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.left_margin = sec.right_margin = MARGIN
    sec.top_margin, sec.bottom_margin = Cm(0.7), Cm(0.7)
    width_cm = 14.8 - 2.0  # largeur utile

    # ---- RECTO ----
    header_band(doc, data.get("titre", ""), data.get("sous_titre", ""),
                width_cm)
    if data.get("meta"):
        meta_block(doc, data["meta"], width_cm)
    for s in data.get("recto", []):
        build_section(doc, s, width_cm, base_fs)

    # ---- VERSO : nouvelle section Word (saut de page fiable) ----
    from docx.enum.section import WD_SECTION
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    sec2.page_width, sec2.page_height = A5_W, A5_H
    sec2.orientation = WD_ORIENT.PORTRAIT
    sec2.left_margin = sec2.right_margin = MARGIN
    sec2.top_margin, sec2.bottom_margin = Cm(0.7), Cm(0.7)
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
