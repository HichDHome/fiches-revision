# -*- coding: utf-8 -*-
"""Validation et migration des fiches JSON.

Les fiches anciennes peuvent ne pas avoir `face`/`numero`, contenir des
lignes de tableau irrégulières ou des sections invalides. Cette module
normalise la structure sans perdre le contenu et signale les sections
ignorées.
"""

TYPES = {"liste", "table", "texte", "attention"}


def normaliser_fiche(d):
    """Retourne (fiche, changements, avertissements).

    Lève aucune exception : les problèmes de structure sont signalés dans
    `avertissements`. La fiche reste exploitable si `recto`/`verso` sont
    des listes ; sinon l'appelant doit refuser le chargement.
    """
    changements = 0
    avertissements = []
    if not isinstance(d, dict):
        return d, changements, ["La fiche n'est pas un objet JSON."]
    for cle in ("recto", "verso"):
        if cle not in d:
            d[cle] = []
            changements += 1
        elif not isinstance(d[cle], list):
            avertissements.append(f"« {cle} » n'est pas une liste.")
    if not isinstance(d.get("meta", {}), dict):
        d["meta"] = {}
        changements += 1

    for face in ("recto", "verso"):
        if not isinstance(d.get(face), list):
            continue
        nouveaux = []
        for i, s in enumerate(d[face], 1):
            if not isinstance(s, dict):
                avertissements.append(
                    f"Section {face} #{i} invalide (ignorée).")
                changements += 1
                continue
            if s.get("type") not in TYPES:
                avertissements.append(
                    f"Section « {s.get('titre', '?')} » : type inconnu "
                    "(ignorée).")
                changements += 1
                continue
            if s.get("face") != face:
                s["face"] = face
                changements += 1
            if not isinstance(s.get("numero"), int):
                s["numero"] = i
                changements += 1
            if s["type"] == "table":
                if not isinstance(s.get("colonnes"), list):
                    s["colonnes"] = []
                    changements += 1
                lignes, modifie = [], False
                for l in s.get("lignes", []):
                    if not isinstance(l, list):
                        l = [l]
                        modifie = True
                    nette = ["" if c is None else str(c) for c in l]
                    if nette != l:
                        modifie = True
                    lignes.append(nette)
                if modifie:
                    s["lignes"] = lignes
                    changements += 1
            elif s["type"] == "liste":
                if not isinstance(s.get("items"), list):
                    s["items"] = []
                    changements += 1
            elif s["type"] == "texte":
                if not isinstance(s.get("paragraphes"), list):
                    s["paragraphes"] = []
                    changements += 1
            elif s["type"] == "attention":
                if not isinstance(s.get("texte"), str):
                    s["texte"] = str(s.get("texte") or "")
                    changements += 1
            nouveaux.append(s)
        d[face] = nouveaux
    return d, changements, avertissements
