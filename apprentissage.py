# -*- coding: utf-8 -*-
"""Apprentissage adaptatif local à partir de l'Encyclo et de ses corrections.

Le fichier est volontairement séparé de ``memoire_fiches.json`` : il contient
uniquement des décisions de classement (conserver/exclure/renommer), pas les
contenus des cours. L'extraction recharge ce profil à chaque analyse.
"""
import json
import os
from datetime import date

import psychologie


def _chemin():
    import memoire
    return os.path.join(memoire.DOSSIER_DONNEES, "apprentissage.json")


def _vide():
    return {"version": 1, "exclusions": {}, "termes_positifs": {},
            "corrections": {}, "historique": []}


def charger():
    try:
        with open(_chemin(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        data = {}
    base = _vide()
    base.update(data or {})
    for cle in ("exclusions", "termes_positifs", "corrections"):
        if not isinstance(base.get(cle), dict):
            base[cle] = {}
    if not isinstance(base.get("historique"), list):
        base["historique"] = []
    return base


def sauvegarder(data):
    """Écriture atomique du petit fichier d'apprentissage."""
    chemin = _chemin()
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    temporaire = chemin + ".tmp"
    with open(temporaire, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(temporaire, chemin)


def _trace(data, terme, decision, **infos):
    data["historique"].append({
        "terme": terme, "decision": decision, "date": date.today().isoformat(),
        **infos,
    })
    data["historique"] = data["historique"][-200:]


def enregistrer_decision(terme, type_entree, decision, ue=None, raison=""):
    """Enregistre une décision humaine de conservation ou d'exclusion."""
    data = charger()
    cle = psychologie.normaliser(terme)
    if not cle:
        return
    ue = ue or "Général"
    if decision == "exclure":
        data["exclusions"][cle] = {
            "type": type_entree, "ue": ue, "raison": raison,
            "date": date.today().isoformat(),
        }
        data["termes_positifs"].pop(cle, None)
    else:
        data["exclusions"].pop(cle, None)
        data["termes_positifs"][cle] = {
            "type": type_entree, "ue": ue, "validation": "utilisateur",
            "date": date.today().isoformat(),
        }
    _trace(data, terme, decision, type_entree=type_entree, ue=ue, raison=raison)
    sauvegarder(data)


def enregistrer_correction(ancien, nouveau, ue=None):
    """Apprends un renommage : l'ancien libellé n'est plus privilégié."""
    data = charger()
    old, new = psychologie.normaliser(ancien), psychologie.normaliser(nouveau)
    if not old or not new:
        return
    ue = ue or "Général"
    if old != new:
        data["corrections"][old] = new
        data["exclusions"][old] = {
            "type": "definition", "ue": ue,
            "raison": f"Terme renommé en « {nouveau} ».",
            "date": date.today().isoformat(),
        }
        data["termes_positifs"].pop(old, None)
    data["termes_positifs"][new] = {
        "type": "definition", "ue": ue, "validation": "utilisateur",
        "date": date.today().isoformat(),
    }
    data["exclusions"].pop(new, None)
    _trace(data, nouveau, "corriger", ancien=ancien, ue=ue)
    sauvegarder(data)


def enregistrer_ue(terme, ue, type_entree="definition"):
    """Mémorise une réattribution d'UE validée par l'utilisateur."""
    data = charger()
    cle = psychologie.normaliser(terme)
    if not cle or not (ue or "").strip():
        return
    data["exclusions"].pop(cle, None)
    data["termes_positifs"][cle] = {
        "type": type_entree, "ue": ue.strip(), "validation": "utilisateur",
        "date": date.today().isoformat(),
    }
    _trace(data, terme, "reclasser", type_entree=type_entree, ue=ue)
    sauvegarder(data)


def _occurrences(entree):
    try:
        return max(1, int(entree.get("occurrences") or 1))
    except (TypeError, ValueError, AttributeError):
        return 1


def _ajouter_encyclo(profil, memoire_data):
    for cle, entree in (memoire_data.get("glossaire") or {}).items():
        nom = (entree.get("terme") or cle or "").strip()
        key = psychologie.normaliser(nom)
        if not key:
            continue
        ancien = profil["termes"].get(key, {})
        origine = ancien.get("origine", "encyclo")
        profil["termes"][key] = {
            "ue": (entree.get("ue") or ancien.get("ue") or "Général"),
            "definition": (entree.get("definition") or
                           ancien.get("definition") or ""),
            "origine": origine,
            "confidence": max(ancien.get("confidence", 0),
                              min(90, 35 + 10 * _occurrences(entree))),
        }
    for cle, entree in (memoire_data.get("auteurs") or {}).items():
        nom = (entree.get("nom") or cle or "").strip()
        key = psychologie.normaliser(nom)
        if key:
            ancien = profil["auteurs"].get(key)
            origine = (ancien.get("origine") if isinstance(ancien, dict)
                       else "lexique" if ancien else "encyclo")
            profil["auteurs"][key] = {
                "ue": entree.get("ue") or "Général", "origine": origine,
                "confidence": max(
                    ancien.get("confidence", 0) if isinstance(ancien, dict) else 0,
                    min(60, 20 + 10 * _occurrences(entree))),
            }


def profil(memoire_data=None):
    """Fusionne lexique, Encyclo et décisions humaines dans un profil neuf."""
    if memoire_data is None:
        import memoire
        memoire_data = memoire.charger()
    profil = psychologie.profil_par_defaut()
    _ajouter_encyclo(profil, memoire_data)
    data = charger()

    # Les exclusions priment sur le lexique et sur l'Encyclo.
    for key, info in data["exclusions"].items():
        profil["exclusions"][key] = info
        profil["termes"].pop(key, None)
        profil["auteurs"].pop(key, None)
        profil["courants"].pop(key, None)

    # Un renommage vaut aussi une exclusion de l'ancien libellé.
    for old, new in data["corrections"].items():
        profil["exclusions"].setdefault(old, {
            "raison": "Ancien libellé corrigé par l'utilisateur."
        })
        profil["termes"].pop(old, None)
        profil["auteurs"].pop(old, None)
        profil["courants"].pop(old, None)
        info = data["termes_positifs"].get(new, {})
        profil["termes"][new] = {
            "ue": info.get("ue") or "Général",
            "definition": info.get("definition", ""),
            "origine": "correction", "confidence": 100,
            "validation": "utilisateur",
        }

    # Les entrées explicitement conservées sont des priorisés humains, même
    # si un mot-clé hors sujet était présent dans leur définition.
    for key, info in data["termes_positifs"].items():
        if key in profil["exclusions"]:
            continue
        profil["termes"][key] = {
            "ue": info.get("ue") or "Général",
            "definition": info.get("definition", ""),
            "origine": "utilisateur", "confidence": 100,
            "validation": "utilisateur",
        }
    profil["corrections"] = dict(data["corrections"])
    return profil


def trouver_entree(glossaire, terme):
    """Retrouve une entrée de l'Encyclo avec normalisation et renommages."""
    if not glossaire:
        return None
    key = psychologie.normaliser(terme)
    for cle, entree in glossaire.items():
        if psychologie.normaliser(entree.get("terme") or cle) == key:
            return entree
    data = charger()
    cible = data["corrections"].get(key)
    if cible:
        for cle, entree in glossaire.items():
            if psychologie.normaliser(entree.get("terme") or cle) == cible:
                return entree
    return None
