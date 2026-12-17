# -*- coding: utf-8 -*-
"""Extrait le texte d'un PDF de cours pour préparer le JSON de la fiche.

Usage :
    python extraire_texte.py mon_cours.pdf                 -> mon_cours.txt
    python extraire_texte.py mon_cours.pdf -o cours.txt
"""
import argparse
import shutil
import subprocess
import sys


def extraire(pdf, out):
    # 1er choix : pdftotext (rapide, garde la mise en page)
    if shutil.which("pdftotext"):
        subprocess.run(["pdftotext", "-layout", pdf, out], check=True)
    else:
        from pypdf import PdfReader
        textes = [p.extract_text() or "" for p in PdfReader(pdf).pages]
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n\n".join(textes))
    print(f"OK : texte extrait -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("-o", "--output", default=None)
    a = ap.parse_args()
    extraire(a.pdf, a.output or (a.pdf.rsplit(".", 1)[0] + ".txt"))
