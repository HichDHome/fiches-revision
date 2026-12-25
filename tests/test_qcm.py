# -*- coding: utf-8 -*-
"""Tests headless du QCM : génération, session et dialogue Flet."""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-qcm-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
import progression
from revision import QcmSession, generer_questions
from fiche_flet import qcm


GLOSSAIRE = {
    f"terme_{i}": {
        "terme": f"Terme {i}",
        "definition": f"Définition suffisamment longue du terme {i} pour le QCM.",
    }
    for i in range(12)
}

questions = generer_questions(GLOSSAIRE, nombre=10, seed=42)
assert len(questions) == 10
for question in questions:
    assert len(question["choix"]) == 4
    assert len(set(question["choix"])) == 4
    assert question["bonne_reponse"] in question["choix"]
    assert question["terme"] and question["definition"]
print("OK génération de 10 QCM avec quatre choix uniques")

session = QcmSession(questions[:2])
assert session.repondre(questions[0]["bonne_reponse"]) is True
assert session.repondre(questions[0]["bonne_reponse"]) is None
assert session.score == 1
assert session.suivant() is True
assert session.repondre("mauvaise réponse") is False
assert session.score == 1
assert session.suivant() is True
assert session.termine and not session.suivant()
print("OK score, double réponse bloquée et fin de session")

assert generer_questions({"seul": {"terme": "Seul", "definition": "Court"}}) == []
print("OK refus d’un QCM avec moins de quatre définitions")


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
        v = c._values.get(cle)
        if isinstance(v, str):
            return v
        v = getattr(c, cle, None)
        if isinstance(v, str):
            return v
        if isinstance(v, ft.Control):
            return texte_de(v)
    return ""


def walk_all(c, predicate, out, seen=None):
    if seen is None:
        seen = set()
    if isinstance(c, ft.Control):
        if id(c) in seen:
            return out
        seen.add(id(c))
        if predicate(c):
            out.append(c)
        for cle in ("content", "controls", "title", "subtitle", "leading",
                    "trailing", "actions"):
            walk_all(getattr(c, cle, None), predicate, out, seen)
        for v in list(c._values.values()):
            if isinstance(v, (ft.Control, list, tuple)):
                walk_all(v, predicate, out, seen)
    elif isinstance(c, (list, tuple)):
        for sub in c:
            walk_all(sub, predicate, out, seen)
    return out


page = FakePage()
messages = []
dlg = qcm.ouvrir_qcm(page, GLOSSAIRE, lambda msg, erreur=False: messages.append(msg))
assert dlg is not None and page.stack
choix = walk_all(dlg, lambda c: isinstance(c, ft.ListTile), [])
assert len(choix) == 4, len(choix)
handler(choix[0], "on_click")(SimpleNamespace())
# La réponse est persistée IMMÉDIATEMENT, sans attendre Suivant/Fermer :
# c'est ce qui évite de tout perdre si la fenêtre est fermée en cours.
suivi_immediate = progression.charger()
assert sum(e["vues"] for e in suivi_immediate["termes"].values()) == 1, \
    suivi_immediate
print("OK réponse QCM persistée immédiatement (avant fermeture)")
btn_suivant = walk_all(
    dlg.actions,
    lambda c: isinstance(c, ft.FilledButton) and texte_de(c) == "Suivant", [])[0]
assert handler(btn_suivant, "disabled") is not True
handler(btn_suivant, "on_click")(SimpleNamespace())
assert not messages, messages
fermer = walk_all(
    dlg.actions,
    lambda c: isinstance(c, ft.TextButton) and texte_de(c) == "Fermer", [])[0]
handler(fermer, "on_click")(SimpleNamespace())
suivi = progression.charger()
assert sum(e["vues"] for e in suivi["termes"].values()) == 1, \
    "la réponse ne doit pas être comptée deux fois"
print("OK dialogue QCM : réponse persistée une seule fois, pas de doublon")
print("TOUS LES TESTS QCM SONT PASSÉS")
