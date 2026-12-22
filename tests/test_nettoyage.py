# -*- coding: utf-8 -*-
"""Tests headless de la détection et du nettoyage guidé des entrées."""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-nettoyage-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
import memoire
from nettoyage import (analyser_entree, candidats_indesirables,
                       est_indesirable)
from fiche_flet import encyclo


# La règle est volontairement conservative : elle signale les domaines
# clairement étrangers, pas les termes ambigus de psychologie.
assert est_indesirable(
    "Buffon", "Cuvier – St Hilaire => naturalisme-transformisme")
assert est_indesirable(
    "Lamarck", "Wallace – Darwin => théories de l’évolution")
assert est_indesirable("Cuisine", "Recette de cuisine italienne")
assert not est_indesirable("Synapse", "Zone de contact entre deux neurones")
assert not est_indesirable("Stimulus", "stimulus visuel de base")
assert not est_indesirable("Notion ambiguë", "Une notion de ton cours")
assert analyser_entree(
    {"nom": "Darwin", "contribution": "Théorie de l’évolution"},
    "auteur")["type"] == "auteur"
print("OK détection conservatrice des entrées hors psychologie")


def faire_memoire():
    m = memoire.charger()
    m["glossaire"] = {
        "buffon": {
            "terme": "Buffon", "definition": "Naturalisme-transformisme",
            "ue": "Général", "type": "definition", "occurrences": 1,
        },
        "cuisine": {
            "terme": "Cuisine", "definition": "Recette de cuisine italienne",
            "ue": "Général", "type": "definition", "occurrences": 1,
        },
        "synapse": {
            "terme": "Synapse", "definition": "Zone de contact entre neurones",
            "ue": "Neurosciences", "type": "definition", "occurrences": 1,
        },
    }
    m["auteurs"] = {}
    memoire.sauvegarder(m)
    return m


m = faire_memoire()
candidats = candidats_indesirables(m)
assert [c["terme"] for c in candidats] == ["Buffon", "Cuisine"]
assert all(c["type"] == "definition" for c in candidats)
print("OK scan du glossaire sans modification automatic")


class FakePage:
    def __init__(self):
        self.stack = []

    def show_dialog(self, dlg):
        self.stack.append(dlg)

    def pop_dialog(self):
        if self.stack:
            self.stack.pop()

    def update(self):
        pass


def handler(c, name):
    return getattr(c, name, None) or c._values.get(name)


def texte_de(c):
    for cle in ("content", "text", "value"):
        value = c._values.get(cle)
        if isinstance(value, str):
            return value
        value = getattr(c, cle, None)
        if isinstance(value, str):
            return value
        if isinstance(value, ft.Control):
            return texte_de(value)
    return ""


def walk(c, predicate):
    if isinstance(c, ft.Control):
        if predicate(c):
            return c
        for cle in ("content", "controls", "actions", "title", "subtitle",
                    "leading", "trailing"):
            resultat = walk(getattr(c, cle, None), predicate)
            if resultat is not None:
                return resultat
        for value in list(c._values.values()):
            if isinstance(value, (ft.Control, list, tuple)):
                resultat = walk(value, predicate)
                if resultat is not None:
                    return resultat
    elif isinstance(c, (list, tuple)):
        for sub in c:
            resultat = walk(sub, predicate)
            if resultat is not None:
                return resultat
    return None


def bouton(dlg_ou_vue, label):
    return walk(dlg_ou_vue, lambda c: isinstance(
        c, (ft.TextButton, ft.FilledButton, ft.FilledTonalButton))
        and texte_de(c) == label)


page = FakePage()
messages = []
vue, _rafraichir = encyclo.construire(
    page, lambda: "Général", lambda msg, erreur=False: messages.append(msg))
btn_nettoyage = bouton(
    vue, "Nettoyer les entrées indésirables")
assert btn_nettoyage is not None
handler(btn_nettoyage, "on_click")(SimpleNamespace())
assert page.stack, "le dialogue de confirmation doit s'ouvrir"
# Aucun candidat n'est supprimé par le simple scan.
assert "buffon" in memoire.charger()["glossaire"]
assert "cuisine" in memoire.charger()["glossaire"]

# Première proposition : garder Buffon, puis passer à la suivante.
dlg = page.stack[-1]
handler(bouton(dlg, "Garder cette entrée"), "on_click")(SimpleNamespace())
assert "buffon" in memoire.charger()["glossaire"]
assert page.stack, "la proposition suivante doit rester ouverte"

# Deuxième proposition : supprimer uniquement Cuisine.
dlg = page.stack[-1]
handler(bouton(dlg, "Supprimer cette entrée"), "on_click")(SimpleNamespace())
m_final = memoire.charger()
assert "buffon" in m_final["glossaire"]
assert "cuisine" not in m_final["glossaire"]
assert "synapse" in m_final["glossaire"]
assert not page.stack
print("OK confirmation individuelle : garder puis supprimer une entrée")
print("TOUS LES TESTS DE NETTOYAGE SONT PASSÉS")
