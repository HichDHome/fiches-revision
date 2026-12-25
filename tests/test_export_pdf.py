# -*- coding: utf-8 -*-
"""Tests headless de l'export PDF : chemins, repli et erreurs."""
import os
import sys
import tempfile
import types

sys.stdout.reconfigure(errors="replace")
# Isoler les données de la machine réelle (mémoire, paramètres…)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-export-pdf-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import export_pdf


def ecrire_pdf(_source, destination):
    with open(destination, "wb") as f:
        f.write(b"%PDF-1.4\ntest headless\n")


with tempfile.TemporaryDirectory(prefix="fiches-export-pdf-") as dossier:
    docx = os.path.join(dossier, "ma fiche.docx")
    with open(docx, "wb") as f:
        f.write(b"docx de test")

    premier = export_pdf.exporter_pdf(docx, convertisseur=ecrire_pdf)
    second = export_pdf.exporter_pdf(docx, convertisseur=ecrire_pdf)
    assert premier.endswith("ma fiche.pdf")
    assert second.endswith("ma fiche (2).pdf")
    assert os.path.getsize(premier) > 0
    assert os.path.getsize(second) > 0
    print("OK export PDF et noms uniques sans écrasement")

    # Vérifie le vrai chemin COM avec un faux Word, sans lancer Microsoft Word.
    evenements = []

    class DocumentFactice:
        def ExportAsFixedFormat(self, OutputFileName, ExportFormat):
            evenements.append(("export", OutputFileName, ExportFormat))
            ecrire_pdf("", OutputFileName)

        def Close(self, _value):
            evenements.append(("close",))

    class DocumentsFactices:
        def Open(self, source, ReadOnly):
            evenements.append(("open", source, ReadOnly))
            return DocumentFactice()

    class WordFactice:
        def __init__(self):
            self.Documents = DocumentsFactices()
            self.Visible = True
            self.DisplayAlerts = 1

        def Quit(self):
            evenements.append(("quit",))

    word_factice = WordFactice()
    client_factice = types.ModuleType("win32com.client")
    client_factice.DispatchEx = lambda _nom: word_factice
    win32_factice = types.ModuleType("win32com")
    win32_factice.__path__ = []
    win32_factice.client = client_factice
    modules_originaux = {nom: sys.modules.get(nom)
                         for nom in ("win32com", "win32com.client")}
    sys.modules["win32com"] = win32_factice
    sys.modules["win32com.client"] = client_factice
    try:
        pdf_word = os.path.join(dossier, "word.pdf")
        export_pdf._convertir_avec_word(docx, pdf_word)
    finally:
        for nom, module in modules_originaux.items():
            if module is None:
                sys.modules.pop(nom, None)
            else:
                sys.modules[nom] = module
    assert os.path.isfile(pdf_word)
    assert word_factice.Visible is False
    assert word_factice.DisplayAlerts == 0
    assert ("export", pdf_word, 17) in evenements
    assert ("close",) in evenements and ("quit",) in evenements
    print("OK conversion Word COM simulée et fermeture des ressources")

    existant = os.path.join(dossier, "existant.pdf")
    with open(existant, "wb") as f:
        f.write(b"ne pas effacer")
    try:
        export_pdf.exporter_pdf(docx, existant, convertisseur=ecrire_pdf)
    except FileExistsError:
        pass
    else:
        raise AssertionError("un PDF existant aurait été écrasé")
    with open(existant, "rb") as f:
        assert f.read() == b"ne pas effacer"
    print("OK refus d’écraser une destination explicite")

    # Le repli est testé avec des convertisseurs factices, sans Word/LibreOffice.
    repli_docx = os.path.join(dossier, "repli.docx")
    with open(repli_docx, "wb") as f:
        f.write(b"docx de test")
    appels = []
    word_originale = export_pdf._convertir_avec_word
    libre_originale = export_pdf._convertir_avec_libreoffice

    def word_indisponible(_source, _destination):
        appels.append("Word")
        raise RuntimeError("Word absent")

    def libre_finale(source, destination):
        appels.append("LibreOffice")
        ecrire_pdf(source, destination)

    export_pdf._convertir_avec_word = word_indisponible
    export_pdf._convertir_avec_libreoffice = libre_finale
    try:
        pdf_repli = export_pdf.exporter_pdf(repli_docx)
    finally:
        export_pdf._convertir_avec_word = word_originale
        export_pdf._convertir_avec_libreoffice = libre_originale
    assert appels == ["Word", "LibreOffice"]
    assert os.path.isfile(pdf_repli)
    print("OK repli Word vers LibreOffice et vérification du fichier")

    # Si aucun convertisseur ne fonctionne, l'erreur reste explicite.
    export_pdf._convertir_avec_word = word_indisponible
    export_pdf._convertir_avec_libreoffice = word_indisponible
    try:
        try:
            export_pdf.exporter_pdf(repli_docx)
        except RuntimeError as ex:
            assert "Word" in str(ex) and "LibreOffice" in str(ex)
        else:
            raise AssertionError("la conversion en échec aurait été acceptée")
    finally:
        export_pdf._convertir_avec_word = word_originale
        export_pdf._convertir_avec_libreoffice = libre_originale
    print("OK erreur explicite si Word et LibreOffice sont indisponibles")

    try:
        export_pdf.exporter_pdf(os.path.join(dossier, "absent.docx"),
                                convertisseur=ecrire_pdf)
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("un DOCX absent aurait été accepté")
    print("OK DOCX absent signalé")

print("TOUS LES TESTS D’EXPORT PDF SONT PASSÉS")
