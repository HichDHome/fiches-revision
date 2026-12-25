# -*- coding: utf-8 -*-
"""Génération et analyse de QCM à partir du glossaire appris."""
import random
import unicodedata

import psychologie


def _normaliser(texte):
    return " ".join((texte or "").strip().lower().split())


def _cle_ue(texte):
    """Normalise un nom d'UE pour les comparaisons (accents inclus)."""
    texte = _normaliser(texte)
    return "".join(c for c in unicodedata.normalize("NFKD", texte)
                   if not unicodedata.combining(c))


def ues_glossaire(glossaire):
    """Retourne les UE réellement présentes dans un glossaire."""
    ues = {(e.get("ue") or "Général").strip() or "Général"
           for e in (glossaire or {}).values()}
    return sorted(ues, key=lambda u: _cle_ue(u))


def generer_questions(glossaire, nombre=10, seed=None, ue=None, priorite=None,
                      a_revoir_seulement=False):
    """Retourne jusqu'à `nombre` questions à choix multiples.

    Chaque question contient le terme, la bonne définition, son UE et quatre
    choix uniques. Au moins quatre définitions distinctes sont nécessaires.
    Si `ue` est fourni, seules les entrées de cette UE sont utilisées.
    `priorite` associe une clé normalisée à un rang (0 = prioritaire) ; les
    termes absents sont traités comme non vus. `seed` reproduit les tirages.
    `a_revoir_seulement=True` ne retient que les notions marquées « à revoir »
    (rang de priorité 0).
    """
    ue_cible = (_cle_ue(ue)
                if ue and _cle_ue(ue) != "toutes les ue" else None)
    entrees = []
    definitions_vues = set()
    for cle, entree in (glossaire or {}).items():
        if ue_cible and _cle_ue(entree.get("ue") or "Général") != ue_cible:
            continue
        terme = (entree.get("terme") or cle or "").strip()
        definition = (entree.get("definition") or "").strip()
        if not terme or len(definition) < 10:
            continue
        if a_revoir_seulement:
            # rang 0 = « à revoir » dans la table de priorité
            if not priorite or priorite.get(
                    psychologie.normaliser(terme)) != 0:
                continue
        cle_definition = _normaliser(definition)
        if cle_definition in definitions_vues:
            continue
        definitions_vues.add(cle_definition)
        entrees.append({
            "terme": terme,
            "definition": definition,
            "ue": (entree.get("ue") or "Général").strip() or "Général",
        })

    if len(entrees) < 4:
        return []
    rng = random.Random(seed)
    if priorite:
        # Le rang prime ; le hasard ne sert qu'à varier les termes de même
        # priorité et conserve des sessions différentes d'une révision à l'autre.
        selection = sorted(
            entrees,
            key=lambda e: (
                priorite.get(psychologie.normaliser(e["terme"]), 1),
                rng.random(),
            ),
        )[:min(nombre, len(entrees))]
    else:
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
            "ue": entree["ue"],
            "choix": choix,
            "bonne_reponse": entree["definition"],
        })
    return questions


class QcmSession:
    """État d'une session : progression, réponses détaillées et score."""

    def __init__(self, questions):
        self.questions = list(questions)
        self.index = 0
        self.score = 0
        self.repondu = False
        self.reponses = []

    @property
    def termine(self):
        return self.index >= len(self.questions)

    def repondre(self, choix):
        """Enregistre une réponse ; retourne True si elle est correcte.

        Retourne None si la question est terminée ou déjà répondue. La réponse
        est conservée avec le terme, l'UE et la bonne réponse pour l'analyse
        finale, sans dépendre de l'interface graphique.
        """
        if self.termine or self.repondu:
            return None
        question = self.questions[self.index]
        correct = choix == question["bonne_reponse"]
        self.repondu = True
        if correct:
            self.score += 1
        self.reponses.append({
            "index": self.index,
            "terme": question["terme"],
            "ue": question.get("ue") or "Général",
            "choix": choix,
            "bonne_reponse": question["bonne_reponse"],
            "correct": correct,
        })
        return correct

    def suivant(self):
        """Passe à la question suivante après une réponse."""
        if self.termine or not self.repondu:
            return False
        self.index += 1
        self.repondu = False
        return True

    def analyse(self):
        """Retourne un bilan chiffré et le détail des réponses.

        Le bilan comprend le score global, le pourcentage, les erreurs et une
        répartition par UE. Les questions non encore répondues sont comptées
        dans le total mais pas dans les réponses enregistrées.
        """
        par_ue = {}
        for question in self.questions:
            nom_ue = question.get("ue") or "Général"
            stats = par_ue.setdefault(
                nom_ue, {"total": 0, "repondues": 0, "correctes": 0})
            stats["total"] += 1
        for reponse in self.reponses:
            stats = par_ue.setdefault(
                reponse["ue"], {"total": 0, "repondues": 0, "correctes": 0})
            stats["repondues"] += 1
            if reponse["correct"]:
                stats["correctes"] += 1
        total = len(self.questions)
        correctes = sum(1 for r in self.reponses if r["correct"])
        return {
            "total": total,
            "repondues": len(self.reponses),
            "correctes": correctes,
            "erreurs": len(self.reponses) - correctes,
            "non_repondues": total - len(self.reponses),
            "pourcentage": round(100 * correctes / total) if total else 0,
            "par_ue": par_ue,
            "reponses": [dict(r) for r in self.reponses],
            "erreurs_detail": [dict(r) for r in self.reponses
                               if not r["correct"]],
        }
