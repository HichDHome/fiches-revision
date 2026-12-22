# -*- coding: utf-8 -*-
"""Propositions de nettoyage hors psychologie, sans suppression automatique.

Les règles sont partagées avec l'extracteur via ``psychologie.py`` et le
profil adaptatif via ``apprentissage.py``. Chaque candidat reste soumis à la
confirmation individuelle de l'utilisateur.
"""
import unicodedata


def _sans_accents(texte):
    return "".join(c for c in unicodedata.normalize(
        "NFKD", (texte or "").lower()) if not unicodedata.combining(c))


def analyser_entree(entree, type_entree="definition", cle=None, profil=None):
    """Retourne un candidat si l'entrée est clairement hors sujet ou artefact.

    Les termes ambigus ne sont jamais proposés comme indésirables. Le profil
    adaptatif permet aux corrections de l'Encyclo d'influencer la suggestion,
    mais aucune modification de la mémoire n'est faite dans cette fonction.
    """
    import psychologie
    entree = entree or {}
    terme = (entree.get("terme") or entree.get("nom") or cle or "").strip()
    detail = (entree.get("definition") or entree.get("contribution")
              or "").strip()
    if not (terme or detail).strip():
        return None
    if profil is None:
        try:
            from apprentissage import profil as construire_profil
            profil = construire_profil()
        except Exception:
            profil = psychologie.profil_par_defaut()
    decision = psychologie.classer_entree(
        terme, detail, profil, type_entree=type_entree, cle=cle)
    if decision["categorie"] not in ("hors_sujet", "artifact"):
        return None
    return {
        "cle": (cle or terme).strip().lower(),
        "type": type_entree,
        "terme": terme,
        "definition": detail,
        "ue": (entree.get("ue") or decision.get("ue") or "Général"),
        "raison": decision["raison"],
    }


def candidats_indesirables(memoire):
    """Scanne le glossaire et les auteurs, sans modifier la mémoire."""
    try:
        from apprentissage import profil as construire_profil
        profil = construire_profil(memoire)
    except Exception:
        profil = None
    candidats = []
    for cle, entree in (memoire.get("glossaire") or {}).items():
        candidat = analyser_entree(entree, "definition", cle, profil=profil)
        if candidat:
            candidats.append(candidat)
    for cle, entree in (memoire.get("auteurs") or {}).items():
        candidat = analyser_entree(entree, "auteur", cle, profil=profil)
        if candidat:
            candidats.append(candidat)
    return sorted(candidats,
                  key=lambda c: (_sans_accents(c["ue"]),
                                 _sans_accents(c["terme"])))


def est_indesirable(terme, definition=""):
    """Raccourci headless pour tester un couple terme/définition."""
    return analyser_entree({"terme": terme, "definition": definition}) is not None
