# -*- coding: utf-8 -*-
"""Progression de révision persistante, par terme et par UE.

Règles volontairement simples et lisibles :
- deux bonnes réponses consécutives → ``acquis`` ;
- une erreur → ``a_revoir`` (et retire le statut acquis) ;
- une seule bonne réponse → ``en_cours`` ;
- absent du fichier de progression → ``non_vu``.

Le fichier est séparé de la mémoire de l'Encyclo et des fiches JSON.
"""
import json
import os
from datetime import date

import psychologie

SEUIL_ACQUIS = 2


def _chemin():
    import memoire
    return os.path.join(memoire.DOSSIER_DONNEES, "progression.json")


def _vide():
    return {"version": 1, "termes": {}, "sessions": []}


def _normaliser(texte):
    """Utilise la même clé que l'extracteur et l'apprentissage adaptatif."""
    return psychologie.normaliser(texte)


def _cle_ue(texte):
    return _normaliser(texte)


def charger():
    try:
        with open(_chemin(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        data = {}
    base = _vide()
    base.update(data or {})
    if not isinstance(base.get("termes"), dict):
        base["termes"] = {}
    if not isinstance(base.get("sessions"), list):
        base["sessions"] = []
    return base


def sauvegarder(data):
    chemin = _chemin()
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    temporaire = chemin + ".tmp"
    with open(temporaire, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(temporaire, chemin)


def _appliquer(data, reponse, quand=None):
    terme = (reponse.get("terme") or "").strip()
    if not terme:
        return None
    cle = _normaliser(terme)
    ue = (reponse.get("ue") or "Général").strip() or "Général"
    entree = data["termes"].setdefault(cle, {
        "terme": terme, "ue": ue, "vues": 0, "correctes": 0, "erreurs": 0,
        "serie_correcte": 0, "acquis": False, "a_revoir": False,
        "derniere_reponse": None, "derniere_date": None,
    })
    entree["terme"] = terme
    entree["ue"] = ue
    entree["vues"] = int(entree.get("vues", 0)) + 1
    correct = bool(reponse.get("correct"))
    if correct:
        entree["correctes"] = int(entree.get("correctes", 0)) + 1
        entree["serie_correcte"] = int(entree.get("serie_correcte", 0)) + 1
        entree["derniere_reponse"] = "correct"
    else:
        entree["erreurs"] = int(entree.get("erreurs", 0)) + 1
        entree["serie_correcte"] = 0
        entree["derniere_reponse"] = "incorrect"
    entree["acquis"] = entree["serie_correcte"] >= SEUIL_ACQUIS
    # Tant que le terme n'est pas acquis, une erreur ancienne le maintient
    # dans la file de révision : une seule bonne réponse ne l'efface pas.
    entree["a_revoir"] = not entree["acquis"] and int(entree["erreurs"]) > 0
    entree["derniere_date"] = quand or date.today().isoformat()
    data["termes"][cle] = entree
    return entree


def enregistrer_reponse(terme, ue="Général", correct=False, quand=None):
    """Enregistre une réponse et retourne l'état mis à jour du terme."""
    data = charger()
    entree = _appliquer(data, {"terme": terme, "ue": ue, "correct": correct},
                        quand=quand)
    sauvegarder(data)
    return entree


def enregistrer_session(reponses, quand=None):
    """Enregistre une session QCM en une seule écriture atomique."""
    data = charger()
    for reponse in reponses or []:
        _appliquer(data, reponse, quand=quand)
    sauvegarder(data)
    return data


def statut(entree):
    if not entree:
        return "non_vu"
    if entree.get("acquis"):
        return "acquis"
    if (entree.get("a_revoir") or entree.get("derniere_reponse") == "incorrect"
            or int(entree.get("erreurs", 0)) > 0):
        return "a_revoir"
    if entree.get("vues"):
        return "en_cours"
    return "non_vu"


def _entrees_glossaire(glossaire, ue=None):
    cible = _cle_ue(ue) if ue and _cle_ue(ue) != "toutes les ue" else None
    for cle, entree in (glossaire or {}).items():
        nom_ue = (entree.get("ue") or "Général").strip() or "Général"
        if cible and _cle_ue(nom_ue) != cible:
            continue
        terme = (entree.get("terme") or cle or "").strip()
        if terme:
            yield terme, nom_ue, entree


def resume_par_ue(glossaire, data=None, ue=None):
    """Retourne les compteurs et le détail des termes pour une ou toutes les UE."""
    data = data if data is not None else charger()
    entrees = []
    for terme, nom_ue, _original in _entrees_glossaire(glossaire, ue):
        cle = _normaliser(terme)
        suivi = data["termes"].get(cle)
        statut_courant = statut(suivi)
        entrees.append({
            "cle": cle, "terme": terme, "ue": nom_ue, "statut": statut_courant,
            "vues": int((suivi or {}).get("vues", 0)),
            "correctes": int((suivi or {}).get("correctes", 0)),
            "erreurs": int((suivi or {}).get("erreurs", 0)),
            "derniere_date": (suivi or {}).get("derniere_date"),
        })
    ordre = {"a_revoir": 0, "en_cours": 1, "non_vu": 2, "acquis": 3}
    entrees.sort(key=lambda e: (ordre.get(e["statut"], 9),
                                _normaliser(e["terme"])))
    total = len(entrees)
    acquis = sum(e["statut"] == "acquis" for e in entrees)
    return {
        "ue": ue or "Toutes les UE",
        "total": total,
        "acquis": acquis,
        "a_revoir": sum(e["statut"] == "a_revoir" for e in entrees),
        "en_cours": sum(e["statut"] == "en_cours" for e in entrees),
        "non_vus": sum(e["statut"] == "non_vu" for e in entrees),
        "pourcentage": round(100 * acquis / total) if total else 0,
        "entrees": entrees,
    }


def resumes_ues(glossaire, data=None):
    """Retourne un résumé par UE présente dans le glossaire."""
    data = data if data is not None else charger()
    ues = sorted({ue for _t, ue, _e in _entrees_glossaire(glossaire)},
                 key=_cle_ue)
    return {ue: resume_par_ue(glossaire, data, ue=ue) for ue in ues}


def ordre_priorite(glossaire, data=None):
    """Priorité du QCM : à revoir, non vus, en cours, puis acquis."""
    data = data if data is not None else charger()
    priorite = {}
    for terme, _ue, _original in _entrees_glossaire(glossaire):
        statut_courant = statut(data["termes"].get(_normaliser(terme)))
        priorite[_normaliser(terme)] = {
            "a_revoir": 0, "non_vu": 1, "en_cours": 2, "acquis": 3,
        }.get(statut_courant, 4)
    return priorite


# ----------------------------------------------------------------------------
# Historique des sessions QCM
# ----------------------------------------------------------------------------
def enregistrer_session_resume(reponses, ue="Toutes les UE", quand=None):
    """Ajoute un résumé de session QCM à l'historique.

    Les réponses elles-mêmes sont persistées individuellement pendant la
    session ; ce résumé sert uniquement à l'historique des scores. Ne pas
    l'appeler si aucune réponse n'a été donnée.
    """
    reponses = [r for r in (reponses or []) if r.get("terme")]
    if not reponses:
        return None
    correctes = sum(1 for r in reponses if r.get("correct"))
    total = len(reponses)
    data = charger()
    entree = {
        "date": (quand or date.today().isoformat()),
        "ue": ue or "Toutes les UE",
        "total": total,
        "correctes": correctes,
        "erreurs": total - correctes,
        "pourcentage": round(100 * correctes / total) if total else 0,
    }
    data["sessions"].append(entree)
    sauvegarder(data)
    return entree


def historique_sessions(data=None, limite=None):
    """Retourne l'historique des sessions QCM, de la plus récente à la plus
    ancienne. `limite` borne le nombre de sessions retournées."""
    data = data if data is not None else charger()
    sessions = list(data.get("sessions") or [])
    sessions.reverse()       # la plus récente d'abord
    return sessions[:limite] if limite else sessions


# ----------------------------------------------------------------------------
# Réinitialisation (contrôle qualité / remise à zéro)
# ----------------------------------------------------------------------------
def reinitialiser_terme(terme):
    """Supprime la progression d'un terme. Retourne True si supprimé."""
    data = charger()
    cle = _normaliser(terme)
    if cle in data["termes"]:
        del data["termes"][cle]
        sauvegarder(data)
        return True
    return False


def reinitialiser_ue(ue):
    """Supprime la progression de toutes les notions d'une UE.

    Retourne le nombre de termes supprimés.
    """
    data = charger()
    cible = _cle_ue(ue)
    a_supprimer = [cle for cle, e in data["termes"].items()
                   if _cle_ue(e.get("ue") or "Général") == cible]
    for cle in a_supprimer:
        del data["termes"][cle]
    if a_supprimer:
        sauvegarder(data)
    return len(a_supprimer)
