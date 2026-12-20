# -*- coding: utf-8 -*-
"""
Lanceur de l'interface Flet de Fiches-Révision (aperçu live).

Usage :
    python fiche_gui.py              # vue Fiche (défaut)
    python fiche_gui.py --vue encyclo   # directement sur l'Encyclo
    python fiche_gui.py --vue ue        # directement sur l'Éditeur UE
"""
import sys

import flet as ft

from fiche_flet import app as app_flet

if __name__ == "__main__":
    if "--vue" in sys.argv:
        i = sys.argv.index("--vue")
        if i + 1 < len(sys.argv):
            app_flet.VUE_INITIALE = sys.argv[i + 1]
    ft.run(app_flet.main, assets_dir=None)
