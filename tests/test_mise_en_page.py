# -*- coding: utf-8 -*-
"""Test headless : preset A4 paysage / 2 A5 et tableaux non scindés."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-page-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import generateur_docx as generateur
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn


SORTIE = os.path.join(tempfile.mkdtemp(prefix="fiche-page-"), "preset.docx")
DATA = {
    "titre": "Preset", "sous_titre": "", "ue": "Général",
    "meta": {"UE": "Test"},
    "mise_en_page": dict(generateur.MISE_EN_PAGE_DEFAUT),
    "recto": [{"type": "table", "titre": "Définitions", "numero": 1,
               "colonnes": ["Terme", "Définition"],
               "lignes": [["a", "b"]]}],
    "verso": [{"type": "texte", "titre": "Texte",
               "paragraphes": ["paragraphe"]}],
}

generateur.generate(DATA, SORTIE, base_fs=7.5)
doc = Document(SORTIE)
section = doc.sections[0]
assert section.orientation == WD_ORIENT.LANDSCAPE
assert abs(section.page_width - generateur.A4L_W) < 1000
assert abs(section.page_height - generateur.A4L_H) < 1000
cols = section._sectPr.find(qn("w:cols"))
assert cols is not None and cols.get(qn("w:num")) == "2"
print("OK A4 paysage avec deux colonnes A5")

assert doc.tables, "aucun tableau généré"
for table in doc.tables:
    assert table.alignment == WD_TABLE_ALIGNMENT.LEFT
    layout = table._tbl.tblPr.find(qn("w:tblLayout"))
    assert layout is not None and layout.get(qn("w:type")) == "fixed"
    for row in table.rows:
        assert row._tr.get_or_add_trPr().find(qn("w:cantSplit")) is not None
print("OK tableaux à largeur fixe, alignés et lignes non scindées")
print("TOUS LES TESTS DE MISE EN PAGE SONT PASSÉS")
