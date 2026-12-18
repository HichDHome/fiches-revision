# -*- coding: utf-8 -*-
"""
Lanceur du module Fiches en interface Flet (aperçu live).

Usage :
    python fiche_gui.py
"""
import flet as ft

from fiche_flet.app import main

if __name__ == "__main__":
    ft.run(main, assets_dir=None)
