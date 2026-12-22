# -*- coding: utf-8 -*-
"""Test headless : les fichiers de config ne dépendent pas du dossier de
lancement (régression « No such file or directory: 'sources.json' »).
"""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-chemins-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import recherche

# Depuis un dossier de travail totalement autre que le dépôt
ancien = os.getcwd()
os.chdir(tempfile.mkdtemp(prefix="fiches-autre-cwd-"))
try:
    sources = recherche.charger_sources().get("sources", {})
    assert sources, "aucune source chargée"
    assert "wikipedia_fr" in sources, sources
    print("OK sources.json résolu indépendamment du CWD :", len(sources),
          "sources")
finally:
    os.chdir(ancien)

print("TOUS LES TESTS CHEMINS SONT PASSÉS")
