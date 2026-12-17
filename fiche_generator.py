# -*- coding: utf-8 -*-
"""
Générateur de fiches de révision A5 (imprimées 2-up sur A4 paysage, recto-verso).

Usage :
    python fiche_generator.py ma_fiche.json -o ma_fiche.pdf
    python fiche_generator.py ma_fiche.json -o ma_fiche.pdf --scale 0.95

Le JSON d'entrée décrit la fiche : voir exemple_CM2_psychopatho.json.
Imprimer le PDF en "2 pages par feuille" + "recto verso" => fiches A5.
"""

import argparse
import json
import sys

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle,
)

# ----------------------------------------------------------------------------
# Palette (modifiable ici)
# ----------------------------------------------------------------------------
C_BAND = colors.HexColor("#1F3A5F")     # bandeau de titre de section
C_BAND_TXT = colors.white
C_ACCENT = colors.HexColor("#8A1C1C")   # accents (filets, "Attention")
C_ROW_ALT = colors.HexColor("#EFF2F6")  # lignes alternées des tableaux
C_GRID = colors.HexColor("#9AA3AD")     # grille des tableaux
C_META_BG = colors.HexColor("#F5F5F0")
C_ATTN_BG = colors.HexColor("#FBEFEF")

PAGE_W, PAGE_H = landscape(A4)          # 841.89 x 595.27 pt
MARGIN = 10 * mm
GUTTER = 7 * mm
HEADER_H = 16 * mm                      # bandeau titre dessiné en haut de page


# ----------------------------------------------------------------------------
# Utilitaires texte
# ----------------------------------------------------------------------------
def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def fit_text(s):
    """Nettoie les caractères non représentables en Helvetica/WinAnsi."""
    repl = {
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2212": "-", "\u00a0": " ", "\u202f": " ",
        "\u2026": "...",
    }
    for k, v in repl.items():
        s = s.replace(k, v)
    return s.encode("cp1252", errors="replace").decode("cp1252")


# ----------------------------------------------------------------------------
# Styles
# ----------------------------------------------------------------------------
def make_styles(scale):
    fs = 8.0 * scale

    def st(name, **kw):
        base = dict(fontName="Helvetica", fontSize=fs, leading=fs * 1.22,
                    textColor=colors.black)
        base.update(kw)
        return ParagraphStyle(name, **base)

    return {
        "body": st("body"),
        "bullet": st("bullet", leftIndent=8, bulletIndent=1,
                     spaceAfter=1.5 * scale),
        "sec_title": st("sec_title", fontName="Helvetica-Bold",
                        fontSize=fs * 1.2, leading=fs * 1.35,
                        textColor=C_BAND_TXT),
        "sec_sub": st("sec_sub", fontSize=fs * 0.88, leading=fs * 1.05,
                      textColor=colors.HexColor("#C9D3E0")),
        "th": st("th", fontName="Helvetica-Bold", fontSize=fs * 0.95,
                 leading=fs * 1.15),
        "td": st("td", fontSize=fs * 0.95, leading=fs * 1.18),
        "meta_k": st("meta_k", fontName="Helvetica-Bold", fontSize=fs * 0.95),
        "attn": st("attn", fontSize=fs, leading=fs * 1.25),
    }


# ----------------------------------------------------------------------------
# Construction des sections
# ----------------------------------------------------------------------------
def section_header(num, titre, sous_titre, styles, col_width):
    left = Paragraph(fit_text(f"<b>{num}. {titre.upper()}</b>"),
                     styles["sec_title"])
    right = (Paragraph(fit_text(sous_titre), styles["sec_sub"])
             if sous_titre else "")
    t = Table([[left, right]], colWidths=[col_width * 0.60, col_width * 0.40])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_BAND),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
    ]))
    return t


def build_section(sec, styles, col_width):
    """Retourne la liste de flowables d'une section."""
    out = [section_header(sec.get("numero", "?"), sec.get("titre", ""),
                          sec.get("sous_titre", ""), styles, col_width),
           Spacer(1, 2.5 * styles["body"].fontSize / 8)]

    kind = sec.get("type", "liste")

    if kind == "liste":
        for item in sec.get("items", []):
            if isinstance(item, dict):        # {"terme": ..., "detail": ...}
                txt = f"<b>{esc(fit_text(item['terme']))}</b> : " \
                      f"{esc(fit_text(item['detail']))}"
            else:
                txt = esc(fit_text(item))
            out.append(Paragraph(txt, styles["bullet"], bulletText="•"))

    elif kind == "table":
        cols = sec.get("colonnes", [])
        rows = sec.get("lignes", [])
        if not rows:
            return out
        n = len(rows[0])
        fracs = sec.get("largeurs")
        if fracs and len(fracs) == n:
            widths = [col_width * f for f in fracs]
        else:
            first = 0.28 if n == 2 else 0.22
            widths = [col_width * first] + \
                     [col_width * (1 - first) / (n - 1)] * (n - 1)
        data = [[Paragraph(fit_text(f"<b>{esc(c)}</b>"), styles["th"])
                 for c in cols]] if cols else []
        for r in rows:
            data.append([Paragraph(fit_text(esc(str(c))), styles["td"])
                         for c in r])
        t = Table(data, colWidths=widths, repeatRows=1 if cols else 0)
        style = [
            ("GRID", (0, 0), (-1, -1), 0.4, C_GRID),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]
        start = 1 if cols else 0
        if cols:
            style.append(("BACKGROUND", (0, 0), (-1, 0), C_ROW_ALT))
        for i in range(start, len(data)):
            if (i - start) % 2 == 1:
                style.append(("BACKGROUND", (0, i), (-1, i), C_ROW_ALT))
        t.setStyle(TableStyle(style))
        out.append(t)

    elif kind == "texte":
        for p in sec.get("paragraphes", []):
            out.append(Paragraph(esc(fit_text(p)), styles["body"]))

    out.append(Spacer(1, 6 * styles["body"].fontSize / 8))
    return out


def build_meta(meta, styles, col_width):
    rows = [[Paragraph(fit_text(f"<b>{esc(k)}</b>"), styles["meta_k"]),
             Paragraph(fit_text(esc(v)), styles["td"])]
            for k, v in meta.items()]
    t = Table(rows, colWidths=[col_width * 0.24, col_width * 0.76])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_META_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, C_GRID),
        ("LINEBELOW", (0, 0), (-1, -2), 0.25, C_GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    return t


def build_attention(texte, styles, col_width):
    t = Table([[Paragraph(fit_text(f"<b>ATTENTION PARTICULIÈRE</b><br/>"
                                   f"{esc(fit_text(texte))}"),
                          styles["attn"])]], colWidths=[col_width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_ATTN_BG),
        ("BOX", (0, 0), (-1, -1), 1.0, C_ACCENT),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


# ----------------------------------------------------------------------------
# Rendu
# ----------------------------------------------------------------------------
def draw_page_title(canvas, doc, titre, sous_titre):
    canvas.saveState()
    y = PAGE_H - MARGIN - 9
    canvas.setFillColor(C_BAND)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(MARGIN, y, fit_text(titre))
    if sous_titre:
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(colors.HexColor("#444444"))
        canvas.drawRightString(PAGE_W - MARGIN, y, fit_text(sous_titre))
    canvas.setStrokeColor(C_ACCENT)
    canvas.setLineWidth(1.2)
    canvas.line(MARGIN, y - 5, PAGE_W - MARGIN, y - 5)
    canvas.restoreState()


def generate(data, out_path, scale=1.0):
    styles = make_styles(scale)
    col_width = (PAGE_W - 2 * MARGIN - GUTTER) / 2
    frame_h = PAGE_H - 2 * MARGIN - HEADER_H

    doc = BaseDocTemplate(out_path, pagesize=landscape(A4),
                          leftMargin=MARGIN, rightMargin=MARGIN,
                          topMargin=MARGIN, bottomMargin=MARGIN,
                          title=data.get("titre", "Fiche de révision"))
    f_left = Frame(MARGIN, MARGIN, col_width, frame_h, id="gauche")
    f_right = Frame(MARGIN + col_width + GUTTER, MARGIN, col_width, frame_h,
                    id="droite")
    doc.addPageTemplates([PageTemplate(
        id="fiche", frames=[f_left, f_right],
        onPage=lambda c, d: draw_page_title(
            c, d, data.get("titre", ""), data.get("sous_titre", "")))])

    left_story, right_story = [], []
    for sec in data.get("colonne_gauche", []):
        if sec.get("type") == "meta":
            left_story.append(build_meta(sec.get("champs", {}), styles,
                                         col_width))
            left_story.append(Spacer(1, 6))
        else:
            left_story += build_section(sec, styles, col_width)
    for sec in data.get("colonne_droite", []):
        if sec.get("type") == "attention":
            right_story.append(Spacer(1, 4))
            right_story.append(build_attention(sec.get("texte", ""), styles,
                                               col_width))
        else:
            right_story += build_section(sec, styles, col_width)

    # Anti-débordement : si la 2e colonne déborde, reportlab crée une 2e page.
    doc.build(left_story + right_story)

    from pypdf import PdfReader  # noqa: vérification optionnelle
    n = len(PdfReader(out_path).pages)
    if n > 1:
        print(f"⚠  Le contenu déborde sur {n} pages. Réduis avec --scale "
              f"(ex. 0.92) ou raccourcis le texte.")
    else:
        print(f"✓ Fiche générée : {out_path} (1 page A4 paysage = "
              f"2 pages A5 recto/verso à l'impression)")


def main():
    ap = argparse.ArgumentParser(description="Générateur de fiches A5")
    ap.add_argument("json", help="Fichier JSON décrivant la fiche")
    ap.add_argument("-o", "--output", default=None, help="PDF de sortie")
    ap.add_argument("--scale", type=float, default=1.0,
                    help="Facteur d'échelle de la police (0.8-1.1)")
    args = ap.parse_args()

    with open(args.json, encoding="utf-8") as f:
        data = json.load(f)
    out = args.output or args.json.rsplit(".", 1)[0] + ".pdf"
    try:
        generate(data, out, args.scale)
    except Exception as e:
        print(f"✗ Erreur : {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
