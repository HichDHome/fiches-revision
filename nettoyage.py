# -*- coding: utf-8 -*-
"""Détection conservative des entrées hors psychologie dans la mémoire.

Ce module ne supprime rien : il propose des candidats à partir du terme et de
leur définition. L'interface demande ensuite une confirmation pour chaque
candidat, afin qu'une heuristique ne puisse jamais effacer une entrée à ta
place.
"""
import unicodedata

from wikipedia_suggestions import est_lien_psychologie


# Compléments au filtre Wikipédia, utile pour les termes de cours qui ne
# mentionnent pas explicitement le mot « psychologie ».
_MOTS_PSYCHO_COMPLEMENT = (
    "mental", "psychique", "cognition", "cognitif", "cognitive",
    "stimulus", "reponse", "perception", "sensation", "attention",
    "memoir", "memoire", "apprentissage", "conditionnement", "comportement",
    "emotion", "motivation", "personnalite", "identite", "developpement",
    "enfant", "adolescent", "adulte", "clinique", "psychopath", "psychiatr",
    "therapie", "sante mentale", "trouble", "syndrome", "diagnostic",
    "neurone", "neuronal", "synapse", "cerebral", "cerveau", "cortical",
    "hemisphere", "neurotransmetteur", "dopamine", "serotonine",
    "freud", "lacan", "jung", "adler", "pavlov", "skinner", "watson",
    "wundt", "piaget", "vygotsky", "bandura", "thorndike", "maslow",
    "rogers", "beck", "william james", "dolto", "behavior",
)

# Domaines suffisamment précis pour signaler un contenu étranger sans
# bloquer les notions validées par le filtre psychologie ci-dessus.
_MOTS_HORS_SUJET = (
    "cuisine", "culinaire", "recette", "ingredient", "gastronom",
    "football", "rugby", "basket", "tennis", "match de foot",
    "voiture", "automobile", "mechanique", "moteur",
    "bourse", "banque", "impot", "finance",
    "naturalisme", "transformisme", "naturaliste", "zoologie",
    "botanique", "geologie", "paleontologie", "evolution",
    "darwin", "lamarck", "buffon", "cuivier", "wallace",
    "par exemple", "exempli gratia", "anglophones", "langue latine",
)

# Ces marqueurs suffisent même si un seul mot hors sujet est détecté.
_MARQUEURS_FORTS = (
    "cuisine", "recette", "ingredient", "football", "voiture",
    "automobile", "naturalisme", "transformisme", "naturaliste",
    "darwin", "lamarck", "buffon", "cuivier", "wallace",
    "par exemple", "exempli gratia", "anglophones", "langue latine",
)


def _sans_accents(texte):
    return "".join(c for c in unicodedata.normalize(
        "NFKD", (texte or "").lower()) if not unicodedata.combining(c))


def _troues(texte, mots):
    return [mot for mot in mots if mot in texte]


def analyser_entree(entree, type_entree="definition", cle=None):
    """Retourne un candidat ssi l'entrée semble clairement hors sujet.

    Une entrée sans indice de psychologie mais sans domaine étranger identifié
    n'est pas signalée : les termes de cours souvent ambigus sont ainsi
    conservés. Le résultat contient les informations nécessaires au dialogue
    de confirmation, mais aucune modification de la mémoire.
    """
    entree = entree or {}
    terme = (entree.get("terme") or entree.get("nom") or cle or "").strip()
    detail = (entree.get("definition") or entree.get("contribution")
              or "").strip()
    texte = _sans_accents(f"{terme} {detail}")
    if not texte.strip():
        return None

    # Le filtre Wikipédia reste la règle de référence ; les compléments
    # couvrent le vocabulaire des cours de psychologie.
    if est_lien_psychologie(terme, detail) or _troues(
            texte, _MOTS_PSYCHO_COMPLEMENT):
        return None

    hors_sujet = _troues(texte, _MOTS_HORS_SUJET)
    if not hors_sujet:
        # Une URL collée dans une définition est généralement un artefact
        # d'extraction, mais reste soumise à la même confirmation humaine.
        if "http" in texte or "://" in texte:
            hors_sujet = ["url"]
        else:
            return None

    marqueurs_forts = _troues(texte, _MARQUEURS_FORTS)
    if len(hors_sujet) < 2 and not marqueurs_forts:
        return None

    if "url" in hors_sujet:
        raison = "Lien ou artefact de extraction, sans lien avec la psychologie."
    else:
        raison = ("Contenu plutôt " + ", ".join(hors_sujet[:3])
                  + " et aucun indice clair de psychologie.")
    return {
        "cle": (cle or terme).strip().lower(),
        "type": type_entree,
        "terme": terme,
        "definition": detail,
        "ue": (entree.get("ue") or "Général"),
        "raison": raison,
    }


def candidats_indesirables(memoire):
    """Scanne le glossaire et les auteurs, sans modifier la mémoire."""
    candidats = []
    for cle, entree in (memoire.get("glossaire") or {}).items():
        candidat = analyser_entree(entree, "definition", cle)
        if candidat:
            candidats.append(candidat)
    for cle, entree in (memoire.get("auteurs") or {}).items():
        candidat = analyser_entree(entree, "auteur", cle)
        if candidat:
            candidats.append(candidat)
    return sorted(candidats,
                  key=lambda c: (_sans_accents(c["ue"]),
                                 _sans_accents(c["terme"])))


def est_indesirable(terme, definition=""):
    """Raccourci headless pour tester la règle sur un couple terme/définition."""
    return analyser_entree({"terme": terme, "definition": definition}) is not None
