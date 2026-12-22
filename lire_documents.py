# -*- coding: utf-8 -*-
"""Lecture des documents de cours dans tous les formats courants.

extraire_fichier(chemin) → texte brut, quel que soit le format :
  - .pdf  : PyMuPDF (+ OCR Tesseract automatique si PDF scanné),
            pypdf en repli ;
  - .docx : python-docx (paragraphes + tableaux + notes) ;
  - .doc  : Microsoft Word via COM (si installé) → conversion .docx
            temporaire, puis lecture ;
  - .one  : OneNote (Windows) via COM : chaque page est publiée en PDF
            temporaire, puis lecture PyMuPDF (OneNote doit être installé
            et avoir déjà ouvert le bloc-notes) ;
  - .txt / .md : lecture directe (encodage détecté).

Aucun contenu n'est stocké ici : le texte est renvoyé à l'interface,
qui l'analyse et le mémorise localement.
"""
import os
import subprocess
import sys
import tempfile

# formats acceptés par la boîte de dialogue de l'interface
EXTENSIONS = (".pdf", ".docx", ".doc", ".one", ".txt", ".md")

MOTIF_FICHIERS = (("Documents de cours", "*.pdf *.docx *.doc *.one *.txt *.md"),
                  ("PDF", "*.pdf"),
                  ("Word", "*.docx *.doc"),
                  ("OneNote", "*.one"),
                  ("Texte", "*.txt *.md"),
                  ("Tous", "*.*"))


def _installer(paquet, progression=None):
    if progression:
        progression(f"Installation de {paquet}…")
    subprocess.run([sys.executable, "-m", "pip", "install", paquet],
                   check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def ocr_pymupdf(doc, progression=None, dpi=200):
    """OCR français de chaque page (images rendues via PyMuPDF).

    Déplacé ici depuis l’ancienne interface Tkinter, dont ce module est le
    seul consommateur.
    """
    import io

    import pytesseract
    from PIL import Image

    exe = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    pytesseract.pytesseract.tesseract_cmd = exe
    tessdata = os.path.join(os.environ.get("LOCALAPPDATA",
                                           os.path.expanduser("~")),
                            "Fiches-Revision", "tessdata")
    config = ""
    if os.path.isdir(tessdata):
        # Tesseract exige des slashs avant ; pas de guillemets (pas d'espaces)
        config = "--tessdata-dir " + tessdata.replace("\\", "/")
    langues = "fra+eng" if os.path.exists(
        os.path.join(tessdata, "fra.traineddata")) else "eng"

    pages_texte = []
    for i, page in enumerate(doc, 1):
        if progression:
            progression(f"OCR page {i}/{len(doc)}…")
        pix = page.get_pixmap(dpi=dpi)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        pages_texte.append(pytesseract.image_to_string(
            img, lang=langues, config=config) or "")
    return pages_texte


def _lire_pdf(chemin, progression=None):
    texte_pages = []
    avec_ocr = False
    try:
        try:
            import pymupdf
        except ImportError:
            _installer("pymupdf", progression)
            import pymupdf
        with pymupdf.open(chemin) as doc:
            if doc.needs_pass:
                doc.authenticate("")    # PDF « protégé » sans mot de passe
            for page in doc:
                texte_pages.append(page.get_text("text") or "")
            total = len(texte_pages)
            if total and sum(len(t.strip()) for t in texte_pages) < 30 * total:
                # PDF scanné → OCR Tesseract (ocr_pymupdf, ce module)
                avec_ocr = True
                texte_pages = ocr_pymupdf(doc, progression)
    except ImportError:
        try:
            from pypdf import PdfReader
        except ImportError:
            _installer("pypdf", progression)
            from pypdf import PdfReader
        texte_pages = [p.extract_text() or ""
                       for p in PdfReader(chemin).pages]
    if progression and avec_ocr:
        progression("OCR terminé.")
    return "\n\n===== PAGE =====\n\n".join(texte_pages)


def _lire_docx(chemin, progression=None):
    try:
        import docx
    except ImportError:
        _installer("python-docx", progression)
        import docx
    d = docx.Document(chemin)
    morceaux = []
    # le corps alterne paragraphes et tableaux dans l'ordre du document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    corps = d.element.body
    for enfant in corps.iterchildren():
        if enfant.tag.endswith("}p"):
            t = Paragraph(enfant, d).text.strip()
            if t:
                morceaux.append(t)
        elif enfant.tag.endswith("}tbl"):
            for ligne in Table(enfant, d).rows:
                cells = [c.text.strip() for c in ligne.cells]
                morceaux.append(" | ".join(c for c in cells if c))
    return "\n".join(morceaux)


def _lire_doc(chemin, progression=None):
    """Ancien format .doc : conversion via Word (COM) si disponible."""
    try:
        import win32com.client as w32      # noqa
    except ImportError:
        _installer("pywin32", progression)
        import win32com.client as w32      # noqa
    import pythoncom
    pythoncom.CoInitialize()
    word = None
    try:
        word = w32.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        docx_tmp = os.path.join(tempfile.gettempdir(),
                                os.path.basename(chemin) + ".docx")
        doc = word.Documents.Open(os.path.abspath(chemin), ReadOnly=True)
        doc.SaveAs2(os.path.abspath(docx_tmp), FileFormat=16)  # wdFormatXMLDocument
        doc.Close(False)
        return _lire_docx(docx_tmp, progression)
    finally:
        if word is not None:
            word.Quit()
        pythoncom.CoUninitialize()


def _lire_onenote(chemin, progression=None):
    """OneNote (Windows) : publie les pages du bloc-notes en PDF
    temporaire, puis lecture PyMuPDF. OneNote doit être installé et le
    bloc-notes connu de OneNote."""
    try:
        import win32com.client as w32      # noqa
    except ImportError:
        _installer("pywin32", progression)
        import win32com.client as w32      # noqa
    import pythoncom
    pythoncom.CoInitialize()
    on = w32.DispatchEx("OneNote.Application")
    cible = os.path.abspath(chemin).lower().replace("/", "\\")
    hierarchie = on.GetHierarchy("", 4)     # 4 = pages
    # retrouve l'id de la page(s) dont le fichier .one correspond
    import xml.etree.ElementTree as ET
    racine = ET.fromstring(hierarchie)
    ids_pages = []
    for page in racine.iter("Page"):
        fichier = (page.get("pathWithSection") or page.get("path") or "")
        if fichier.lower().replace("/", "\\") == cible:
            ids_pages.append(page.get("ID"))
    if not ids_pages:
        # le chemin donné est la section elle-même ? on exporte tout
        for page in racine.iter("Page"):
            fichier = (page.get("pathWithSection")
                       or page.get("path") or "")
            if fichier.lower().replace("/", "\\").startswith(
                    cible.rsplit(".", 1)[0]):
                ids_pages.append(page.get("ID"))
    if not ids_pages:
        raise ValueError(
            "Bloc-notes OneNote introuvable dans OneNote — ouvrez-le une "
            "fois dans OneNote, ou exportez la section en PDF.")
    morceaux = []
    pdf_tmp = os.path.join(tempfile.gettempdir(), "psychodata_onenote.pdf")
    for i, pid in enumerate(ids_pages, 1):
        if progression:
            progression(f"OneNote : page {i}/{len(ids_pages)}…")
        try:
            os.remove(pdf_tmp)
        except OSError:
            pass
        on.Publish(pid, pdf_tmp, 2, "")     # 2 = pfPDF
        morceaux.append(_lire_pdf(pdf_tmp))
    os.path.exists(pdf_tmp) and os.remove(pdf_tmp)
    return "\n\n".join(morceaux)


def _lire_txt(chemin):
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            with open(chemin, encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    with open(chemin, encoding="utf-8", errors="replace") as f:
        return f.read()


def extraire_fichier(chemin, progression=None):
    """Texte brut de n'importe quel document de cours supporté."""
    ext = os.path.splitext(chemin)[1].lower()
    if progression:
        progression(f"Lecture de {os.path.basename(chemin)}…")
    if ext == ".pdf":
        return _lire_pdf(chemin, progression)
    if ext == ".docx":
        return _lire_docx(chemin, progression)
    if ext == ".doc":
        return _lire_doc(chemin, progression)
    if ext == ".one":
        return _lire_onenote(chemin, progression)
    if ext in (".txt", ".md"):
        return _lire_txt(chemin)
    raise ValueError(f"Format non pris en charge : {ext}")


def extraire_plusieurs(chemins, progression=None):
    """Texte concaténé de plusieurs documents, avec séparateurs clairs."""
    morceaux = []
    for i, chemin in enumerate(chemins, 1):
        if progression:
            progression(f"Document {i}/{len(chemins)} : "
                        f"{os.path.basename(chemin)}")
        texte = extraire_fichier(chemin, progression)
        morceaux.append(f"===== {os.path.basename(chemin)} =====\n{texte}")
    return "\n\n".join(morceaux)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(
        description="Extraction de texte (PDF, Word, OneNote, texte).")
    ap.add_argument("fichiers", nargs="+")
    args = ap.parse_args()
    print(extraire_plusieurs(args.fichiers)[:3000])
