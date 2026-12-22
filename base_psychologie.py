# -*- coding: utf-8 -*-
"""Base psychologique locale partagée par l'Encyclo et l'extracteur.

La source de vérité reste ``psychologie.LEXIQUE_TERMS`` : ce module ne
duplique pas les définitions. L'injection dans la mémoire est facultative et
ne remplace jamais une entrée existante, notamment une correction humaine.
"""
import copy
from datetime import date

import psychologie

SOURCE = "lexique_psychologie"


def entries_base():
    """Retourne les notions de départ sous forme de dictionnaire."""
    return [
        {
            "terme": terme,
            "ue": ue,
            "definition": definition,
            "type": "definition",
            "origine": SOURCE,
        }
        for terme, ue, definition in psychologie.LEXIQUE_TERMS
    ]


def fusionner(glossaire, quand=None):
    """Fusionne la base sans écraser les entrées existantes.

    Retourne ``(glossaire_fusionne, termes_ajoutes, termes_ignores)``. La
    comparaison ignore la casse, les accents et la ponctuation, comme le
    profil utilisé par l'extracteur. Les nouvelles clés restent en minuscules
    pour rester compatibles avec ``memoire.enregistrer_fiche``.
    """
    resultat = copy.deepcopy(glossaire or {})
    existants = {}
    for cle, entree in resultat.items():
        nom = (entree.get("terme") or cle or "").strip()
        cle_normalisee = psychologie.normaliser(nom)
        if cle_normalisee:
            existants.setdefault(cle_normalisee, cle)

    ajoutees, ignorees = [], []
    maj = quand or date.today().isoformat()
    for entree in entries_base():
        terme = entree["terme"]
        cle_normalisee = psychologie.normaliser(terme)
        if cle_normalisee in existants:
            ignorees.append(terme)
            continue
        cle = terme.strip().lower()
        if cle in resultat:
            ignorees.append(terme)
            continue
        resultat[cle] = {
            "terme": terme,
            "definition": entree["definition"],
            "fiches": [],
            "occurrences": 1,
            "ue": entree["ue"],
            "type": "definition",
            "source": SOURCE,
            "origine": SOURCE,
            "maj": maj,
        }
        existants[cle_normalisee] = cle
        ajoutees.append(terme)
    return resultat, ajoutees, ignorees


def injecter_dans_memoire(quand=None):
    """Ajoute les notions absentes au glossaire persisté.

    Aucune écriture n'est faite si tout est déjà présent. La fonction retourne
    les listes des termes ajoutés et ignorés pour afficher un bilan explicite.
    """
    import memoire

    memoire_data = memoire.charger()
    glossaire, ajoutees, ignorees = fusionner(
        memoire_data.get("glossaire", {}), quand=quand)
    if ajoutees:
        memoire_data["glossaire"] = glossaire
        memoire.sauvegarder(memoire_data)
    return {"ajoutees": ajoutees, "ignorees": ignorees}
