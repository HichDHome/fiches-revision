# -*- coding: utf-8 -*-
"""Export d'une fiche DOCX en PDF, sans écraser les fichiers existants.

Word est utilisé via COM lorsqu'il est disponible. LibreOffice est un repli
headless. Les deux convertisseurs sont isolés pour permettre des tests sans
logiciel de bureau ni conversion réelle.
"""
import os
import shutil
import subprocess
import tempfile


def _chemin_unique_pdf(chemin_docx):
    """Choisis ``fiche.pdf``, puis ``fiche (2).pdf``, etc."""
    base = os.path.splitext(chemin_docx)[0]
    candidat = base + ".pdf"
    numero = 2
    while os.path.exists(candidat):
        candidat = f"{base} ({numero}).pdf"
        numero += 1
    return candidat


def _verifier_pdf(chemin_pdf):
    if not os.path.isfile(chemin_pdf) or os.path.getsize(chemin_pdf) == 0:
        raise RuntimeError("le convertisseur n'a pas produit de PDF exploitable")


def _convertir_avec_word(chemin_docx, chemin_pdf):
    """Convertit avec une instance Word privée, toujours refermée."""
    try:
        import win32com.client
    except ImportError as ex:
        raise RuntimeError("pywin32 n'est pas installé") from ex
    try:
        import pythoncom
    except ImportError:
        pythoncom = None

    word = None
    document = None
    com_initialise = None
    try:
        # La conversion est lancée depuis un thread de l'interface Flet.
        if pythoncom is not None:
            pythoncom.CoInitialize()
            com_initialise = pythoncom
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        document = word.Documents.Open(chemin_docx, ReadOnly=True)
        # 17 = wdExportFormatPDF dans l'objet Word.
        document.ExportAsFixedFormat(
            OutputFileName=chemin_pdf, ExportFormat=17)
    finally:
        if document is not None:
            try:
                document.Close(False)
            except Exception:
                pass
        if word is not None:
            try:
                word.Quit()
            except Exception:
                pass
        if com_initialise is not None:
            try:
                com_initialise.CoUninitialize()
            except Exception:
                pass


def _convertir_avec_libreoffice(chemin_docx, chemin_pdf):
    """Convertit avec LibreOffice dans un dossier temporaire."""
    executable = shutil.which("libreoffice") or shutil.which("soffice")
    if not executable:
        raise RuntimeError("LibreOffice/soffice est introuvable")

    dossier = tempfile.mkdtemp(prefix="fiches-pdf-")
    try:
        resultat = subprocess.run(
            [executable, "--headless", "--convert-to", "pdf",
             "--outdir", dossier, chemin_docx],
            capture_output=True, text=True, timeout=120)
        if resultat.returncode != 0:
            detail = (resultat.stderr or resultat.stdout or "").strip()
            raise RuntimeError(detail or "LibreOffice a échoué")
        produit = os.path.join(
            dossier, os.path.splitext(os.path.basename(chemin_docx))[0] + ".pdf")
        if not os.path.isfile(produit):
            raise RuntimeError("LibreOffice n'a pas produit le PDF attendu")
        shutil.move(produit, chemin_pdf)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


def exporter_pdf(chemin_docx, chemin_pdf=None, convertisseur=None):
    """Convertit ``chemin_docx`` et retourne le chemin du PDF créé.

    Sans ``chemin_pdf``, un nom unique est choisi pour préserver les exports
    précédents. ``convertisseur`` est une fonction de test optionnelle qui
    reçoit `(docx, pdf)` et doit écrire le PDF à cette destination.
    """
    chemin_docx = os.path.abspath(os.fspath(chemin_docx))
    if not os.path.isfile(chemin_docx):
        raise FileNotFoundError(f"Fiche DOCX introuvable : {chemin_docx}")

    if chemin_pdf is None:
        chemin_pdf = _chemin_unique_pdf(chemin_docx)
    else:
        chemin_pdf = os.path.abspath(os.fspath(chemin_pdf))
        if os.path.exists(chemin_pdf):
            raise FileExistsError(f"PDF déjà existant : {chemin_pdf}")
    if os.path.splitext(chemin_pdf)[1].lower() != ".pdf":
        raise ValueError("La destination doit porter l’extension .pdf")
    chemin_pdf = os.path.abspath(chemin_pdf)

    if convertisseur is not None:
        try:
            convertisseur(chemin_docx, chemin_pdf)
            _verifier_pdf(chemin_pdf)
            return chemin_pdf
        except Exception as ex:
            if os.path.isfile(chemin_pdf):
                os.remove(chemin_pdf)
            raise RuntimeError(f"Échec de l’export PDF : {ex}") from ex

    erreurs = []
    for nom, fonction in (("Word", _convertir_avec_word),
                          ("LibreOffice", _convertir_avec_libreoffice)):
        try:
            fonction(chemin_docx, chemin_pdf)
            _verifier_pdf(chemin_pdf)
            return chemin_pdf
        except Exception as ex:
            erreurs.append(f"{nom} : {ex}")
            # Un échec peut laisser un fichier partiel ; il est supprimé pour
            # permettre au repli d'utiliser la même destination.
            if os.path.isfile(chemin_pdf):
                os.remove(chemin_pdf)
    raise RuntimeError(
        "Conversion PDF impossible. " + " | ".join(erreurs)
        + ". Installe Microsoft Word ou LibreOffice, puis réessaie.")
