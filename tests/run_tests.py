# -*- coding: utf-8 -*-
"""Exécute tous les tests headless du dépôt, chacun dans son processus.

Usage : python tests/run_tests.py
"""
import os
import subprocess
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))


def main():
    tests = sorted(f for f in os.listdir(DOSSIER)
                   if f.startswith("test_") and f.endswith(".py"))
    echecs = []
    for nom in tests:
        print(f"\n=== {nom} ===")
        resultat = subprocess.run(
            [sys.executable, os.path.join(DOSSIER, nom)],
            capture_output=True, text=True, errors="replace")
        sys.stdout.write(resultat.stdout)
        sys.stderr.write(resultat.stderr)
        if resultat.returncode != 0:
            echecs.append(nom)
    if echecs:
        print("\nÉCHECS : " + ", ".join(echecs))
        return 1
    print(f"\n{len(tests)} tests passés.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
