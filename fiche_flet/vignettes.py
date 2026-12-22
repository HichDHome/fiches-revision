# -*- coding: utf-8 -*-
"""Génération de miniatures PNG pour les documents injectés.

- PDF : rendu de la première page avec PyMuPDF ;
- DOCX / TXT / MD : aperçu texte mis en page avec Pillow ;
- autres formats (OneNote…) : None, l'interface affiche une icône.

Module sans dépendance à l'interface graphique.
"""
import io
import os

LARGEUR, HAUTEUR = 600, 800   # ratio approximatif A5


def png_apercu(chemin):
    """Octets PNG d'une miniature de la première page, ou None."""
    try:
        ext = os.path.splitext(chemin)[1].lower()
        if ext == ".pdf":
            return _png_pdf(chemin)
        if ext == ".docx":
            return _png_texte(chemin, _texte_docx(chemin))
        if ext in (".txt", ".md"):
            with open(chemin, encoding="utf-8", errors="replace") as f:
                return _png_texte(chemin, f.read())
    except Exception:
        return None
    return None


def _png_pdf(chemin):
    import pymupdf
    with pymupdf.open(chemin) as doc:
        if doc.page_count == 0:
            return None
        page = doc[0]
        zoom = LARGEUR / max(page.rect.width, 1)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        return pix.tobytes("png")


def _texte_docx(chemin):
    import docx
    d = docx.Document(chemin)
    return "\n".join(p.text for p in d.paragraphs if p.text.strip())


def _police(taille, gras=False):
    from PIL import ImageFont
    nom = "segoeuib.ttf" if gras else "segoeui.ttf"
    dossier = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    chemin = os.path.join(dossier, nom)
    if os.path.exists(chemin):
        try:
            return ImageFont.truetype(chemin, taille)
        except Exception:
            pass
    return ImageFont.load_default()


def _wrapper(draw, texte, police, largeur_max):
    lignes, courante = [], ""
    for mot in texte.split():
        essai = (courante + " " + mot).strip()
        if draw.textlength(essai, font=police) <= largeur_max:
            courante = essai
        else:
            if courante:
                lignes.append(courante)
            courante = mot
    if courante:
        lignes.append(courante)
    return lignes


def _png_texte(chemin, texte):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (LARGEUR, HAUTEUR), "white")
    draw = ImageDraw.Draw(img)
    police_titre = _police(26, gras=True)
    police = _police(20)
    nom = os.path.splitext(os.path.basename(chemin))[0]
    draw.text((30, 30), nom[:40], fill="#182742", font=police_titre)
    draw.line((30, 80, LARGEUR - 30, 80), fill="#DDE4F0", width=2)
    corps = " ".join((texte or "").split())[:1200]
    if not corps:
        ext = os.path.splitext(chemin)[1].lower().lstrip(".").upper()
        corps = f"{ext} — aperçu texte non disponible"
    y = 100
    for ligne in _wrapper(draw, corps, police, LARGEUR - 60):
        if y > HAUTEUR - 40:
            break
        draw.text((30, y), ligne, fill="#182742", font=police)
        y += 28
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
