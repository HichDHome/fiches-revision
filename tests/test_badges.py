# -*- coding: utf-8 -*-
"""Tests des badges du bandeau : boutons fixes, pictos animés."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-badges-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
from fiche_flet import logos


class FakePage:
    def __init__(self):
        self.mises_a_jour = 0

    def update(self):
        self.mises_a_jour += 1


# Badge sans animation : clic branché sur l’action, bouton sans animation
appels = []
badge = logos._badge(ft.Icons.SCHOOL, "#FF00C989", "UE",
                     action=lambda e: appels.append(e))
assert badge.on_click is not None
badge.on_click(None)
assert len(appels) == 1
assert badge.on_hover is None
assert badge.animate_scale is None and badge.animate_rotation is None
print("OK badge sans animation : clic branché, bouton fixe")

# Badge avec animation : le clic arme le tremblement et appelle l’action
page = FakePage()
anim = {"t": 0.0, "page": page, "entrees": []}
clics = []
badge = logos._badge(ft.Icons.PSYCHOLOGY, "#FF6C5CE7", "Cognition",
                     action=lambda e: clics.append(e), anim=anim, index=0)
assert len(anim["entrees"]) == 1
entree = anim["entrees"][0]
assert badge.on_hover is not None
badge.on_click(None)
assert clics, "l’action doit être appelée au clic"
assert entree["clic_jusqu_a"] > 0, "le clic doit armer le tremblement"
assert badge.animate_scale is None and badge.animate_rotation is None
print("OK badge animé : tremblement armé au clic, bouton fixe")

# Survol : seul le picto change d’échelle, le badge reste fixe
badge.on_hover(type("Evt", (), {"data": "true"})())
assert entree["icone"].scale.scale == 1.06
badge.on_hover(type("Evt", (), {"data": "false"})())
assert entree["icone"].scale.scale == 1.0
assert page.mises_a_jour >= 2
print("OK survol quasi imperceptible du picto uniquement")

# Bandeau Encyclo construit avec une page factice : pas de coroutine lancée
bandeau = logos.bandeau_encyclo(page=FakePage())
assert bandeau is not None
print("OK bandeau Encyclo construit sans page réelle")

# Généralisation : tous les bandeaux utilisent le même état d’animation par page
class PageFactice:
    pass


page_factice = PageFactice()
etat1 = logos._etat_animation(page_factice)
etat2 = logos._etat_animation(page_factice)
assert etat1 is etat2 and etat1["lance"] is False
print("OK état d’animation unique partagé par page")

for badges in (logos.BADGES_FICHE, logos.BADGES_UE):
    bandeau = logos.bandeau_section(
        "Titre", "Sous-titre", badges=badges, page=FakePage(), animer=True)
    assert bandeau is not None
print("OK bandeaux Fiche et UE construits avec animation demandée")
print("TOUS LES TESTS BADGES SONT PASSÉS")
