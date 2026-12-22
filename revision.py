# -*- coding: utf-8 -*-
"""Génération de QCM à partir du glossaire appris."""
import random


def _normaliser(texte):
    return " ".join((texte or "").strip().lower().split())


def generer_questions(glossaire, nombre=10, seed=None):
    """Retourne jusqu'à `nombre` questions à choix multiples.

    Chaque question contient le terme, la bonne définition et quatre choix
    uniques. Au moins quatre définitions distinctes sont nécessaires.
    `seed` permet de reproduire une série dans les tests.
    """
    entrees = []
    definitions_vues = set()
    for cle, entree in (glossaire or {}).items():
        terme = (entree.get("terme") or cle or "").strip()
        definition = (entree.get("definition") or "").strip()
        if not terme or len(definition) < 10:
            continue
        cle_definition = _normaliser(definition)
        if cle_definition in definitions_vues:
            continue
        definitions_vues.add(cle_definition)
        entrees.append({"terme": terme, "definition": definition})

    if len(entrees) < 4:
        return []
    rng = random.Random(seed)
    selection = rng.sample(entrees, min(nombre, len(entrees)))
    questions = []
    for entree in selection:
        autres = [e["definition"] for e in entrees
                  if e is not entree]
        if len(autres) < 3:
            continue
        choix = [entree["definition"]] + rng.sample(autres, 3)
        rng.shuffle(choix)
        questions.append({
            "terme": entree["terme"],
            "definition": entree["definition"],
            "choix": choix,
            "bonne_reponse": entree["definition"],
        })
    return questions


class QcmSession:
    """État d'une session de QCM : index, réponses et score."""

    def __init__(self, questions):
        self.questions = list(questions)
        self.index = 0
        self.score = 0
        self.repondu = False

    @property
    def termine(self):
        return self.index >= len(self.questions)

    def repondre(self, choix):
        """Enregistre une réponse ; retourne True si elle est correcte.

        Retourne None si la question est terminée ou déjà répondue.
        """
        if self.termine or self.repondu:
            return None
        correct = choix == self.questions[self.index]["bonne_reponse"]
        self.repondu = True
        if correct:
            self.score += 1
        return correct

    def suivant(self):
        """Passe à la question suivante après une réponse."""
        if self.termine or not self.repondu:
            return False
        self.index += 1
        self.repondu = False
        return True
