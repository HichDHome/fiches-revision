# -*- coding: utf-8 -*-
"""Tests headless du QCM par UE et de l'analyse détaillée des réponses."""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-qcm-ue-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
import progression
from revision import QcmSession, generer_questions, ues_glossaire
from fiche_flet import qcm


GLOSSAIRE = {
    "a": {"terme": "Mémoire", "definition": "Définition assez longue de la mémoire pour tester le QCM.", "ue": "Cognition"},
    "b": {"terme": "Attention", "definition": "Définition assez longue de l'attention pour tester le QCM.", "ue": "Cognition"},
    "c": {"terme": "Perception", "definition": "Définition assez longue de la perception pour tester le QCM.", "ue": "Cognition"},
    "d": {"terme": "Émotion", "definition": "Définition assez longue de l'émotion pour tester le QCM.", "ue": "Cognition"},
    "e": {"terme": "Synapse", "definition": "Définition assez longue de la synapse pour tester le QCM.", "ue": "Neurosciences"},
    "f": {"terme": "Neurone", "definition": "Définition assez longue du neurone pour tester le QCM.", "ue": "Neurosciences"},
}

assert ues_glossaire(GLOSSAIRE) == ["Cognition", "Neurosciences"]
questions_ue = generer_questions(GLOSSAIRE, nombre=10, seed=7, ue="Cognition")
assert len(questions_ue) == 4
assert {q["ue"] for q in questions_ue} == {"Cognition"}
assert generer_questions(GLOSSAIRE, ue="Neurosciences") == []
print("OK génération d’un QCM limité à une UE")

session = QcmSession(questions_ue)
for i, question in enumerate(questions_ue):
    choix = "mauvaise réponse" if i == 0 else question["bonne_reponse"]
    assert session.repondre(choix) is (i != 0)
    assert session.repondre(choix) is None  # pas de double compte
    assert session.suivant() is True
analyse = session.analyse()
assert session.termine
assert analyse["total"] == 4
assert analyse["correctes"] == 3
assert analyse["erreurs"] == 1
assert analyse["pourcentage"] == 75
assert analyse["par_ue"]["Cognition"]["correctes"] == 3
assert analyse["erreurs_detail"][0]["terme"] == questions_ue[0]["terme"]
assert len(analyse["reponses"]) == 4
print("OK historique, score, erreurs et analyse par UE")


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
        for value in list(c._values.values()):
            if isinstance(value, (ft.Control, list, tuple)):
                walk_all(value, predicate, out, seen)
    elif isinstance(c, (list, tuple)):
        for sub in c:
            walk_all(sub, predicate, out, seen)
    return out


page = FakePage()
messages = []
dlg = qcm.ouvrir_qcm(page, GLOSSAIRE, lambda msg, erreur=False: messages.append(msg),
                     ue="Cognition")
assert dlg is not None and not messages
for _ in range(4):
    choix = walk_all(dlg, lambda c: isinstance(c, ft.ListTile), [])
    assert len(choix) == 4
    handler(choix[0], "on_click")(SimpleNamespace())
    suivant = walk_all(
        dlg.actions,
        lambda c: isinstance(c, ft.FilledButton) and texte_de(c) == "Suivant",
        [])[0]
    handler(suivant, "on_click")(SimpleNamespace())

textes = walk_all(dlg, lambda c: isinstance(c, ft.Text), [])
contenu = " ".join(texte_de(t) for t in textes)
assert "Analyse du QCM" in contenu
assert "Score final" in contenu
assert "Cognition" in contenu
suivi = progression.charger()
assert len(suivi["termes"]) == 4
assert sum(e["vues"] for e in suivi["termes"].values()) == 4
print("OK dialogue QCM : bilan final affiché et progression persistée")
print("TOUS LES TESTS QCM UE/ANALYSE SONT PASSÉS")
