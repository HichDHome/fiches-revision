# -*- coding: utf-8 -*-
"""Connaissances de base et règles de pertinence pour la psychologie.

Ce module est volontairement local et déterministe : il ne prétend pas à une
intelligence artificielle autonome. Il fournit un lexique de départ, des
règles conservatrices et un profil que ``apprentissage.py`` enrichit avec
l'Encyclo et les corrections de l'utilisateur.
"""
import re
import unicodedata


# Lexique de départ : (terme, UE, définition courte). Les definitions ne sont
# pas injectées automatiquement dans les fiches ; elles servent à reconnaître
# les notions et à documenter le fonctionnement de l'extracteur.
LEXIQUE_TERMS = (
    ("mémoire", "Cognition", "Processus de codage, stockage et récupération de l'information."),
    ("attention", "Cognition", "Processus de sélection et de prioritisation de l'information."),
    ("perception", "Cognition", "Interprétation des informations sensorielles."),
    ("conscience", "Cognition", "Expérience subjective du monde et de soi."),
    ("apprentissage", "Cognition", "Acquisition durable de connaissances, compétences ou comportements."),
    ("conditionnement classique", "Cognition", "Apprentissage par association entre un stimulus et une réponse."),
    ("conditionnement opérant", "Cognition", "Apprentissage par les conséquences d'un comportement."),
    ("renforcement", "Cognition", "Conséquence qui augmente la probabilité d'un comportement."),
    ("biais cognitif", "Cognition", "Tendance systématique à déformer le jugement ou le traitement de l'information."),
    ("mémoire de travail", "Cognition", "Système de maintien et de manipulation temporaire de l'information."),
    ("stimulus", "Cognition", "Événement ou stimulation susceptible de provoquer une réponse."),
    ("réponse", "Cognition", "Réaction observable ou latente à un stimulus."),
    ("émotion", "Cognition", "Réaction psycho-physiologique liée à une évaluation de la situation."),
    ("motivation", "Cognition", "Processus qui active, oriente et maintient un comportement."),
    ("personnalité", "Cognition", "Organisation relativement stable des pensées, émotions et comportements."),
    ("zone proximale de développement", "Développement", "Distance entre ce que l'enfant fait seul et ce qu'il réussit avec aide."),
    ("attachement", "Développement", "Lien affectif durable entre un enfant et ses figures de soin."),
    ("développement", "Développement", "Transformations progressives des fonctions psycho-physiques au cours de la vie."),
    ("socialisation", "Développement", "Processus d'intégration aux normes et aux groupes sociaux."),
    ("neurone", "Neurosciences", "Cellule spécialisée dans la réception et la transmission de l'information nerveuse."),
    ("synapse", "Neurosciences", "Zone de communication entre deux neurones."),
    ("neurotransmetteur", "Neurosciences", "Molécule qui transmet le signal d'un neurone à un autre."),
    ("dopamine", "Neurosciences", "Neurotransmetteur impliqué notamment dans la motivation et le contrôle moteur."),
    ("sérotonine", "Neurosciences", "Neurotransmetteur impliqué notamment dans l'humeur et le sommeil."),
    ("cortex préfrontal", "Neurosciences", "Région du lobe frontal associée au contrôle exécutif."),
    ("amygdale", "Neurosciences", "Structure limbique associée notamment aux émotions."),
    ("hippocampe", "Neurosciences", "Structure impliquée notamment dans la mémoire épisodique."),
    ("psychanalyse", "Courants", "Courant centré sur l'inconscient, les conflits psychiques et les mécanismes de défense."),
    ("béhaviorisme", "Courants", "Courant qui étudie les comportements observables et leurs conditions d'apprentissage."),
    ("cognitivisme", "Courants", "Courant qui étudie les processus de traitement de l'information."),
    ("humanisme", "Courants", "Courant centré sur le potentiel, la subjectivité et la réalisation de soi."),
    ("psychopathologie", "Clinique", "Étude des troubles et des fonctionnement psychique pathologique."),
    ("dépression", "Clinique", "Trouble caractérisé notamment par une humeur dépressive et une perte d'intérêt."),
    ("anxiété", "Clinique", "État d'anticipation d'un danger avec tension psychique et physique."),
    ("schizophrénie", "Clinique", "Trouble psychiatrique complexe impliquant la perception, la pensée et le comportement."),
    ("thérapie cognitivo-comportementale", "Clinique", "Approche thérapeutique associant cognition et apprentissage."),
    ("stress", "Clinique", "Réaction à une demande perçue comme dépassant les ressources de l'individu."),
    ("trauma", "Clinique", "Expérience qui dépasse les capacités d'adaptation psychique de l'individu."),
    ("attitude", "Psychologie sociale", "Disposition relativement durable à évaluer favorablement ou défavorablement un objet."),
    ("conformisme", "Psychologie sociale", "Adaptation du comportement ou des opinions à la pression du groupe."),
    ("obéissance", "Psychologie sociale", "Exécution d'un ordre émis par une autorité."),
    ("groupe", "Psychologie sociale", "Ensemble d'individus en interaction et partageant des normes ou des objectifs."),
    ("variable indépendante", "Méthodologie", "Variable manipulée ou étudiée comme cause possible dans une expérience."),
    ("variable dépendante", "Méthodologie", "Variable mesurée pour évaluer l'effet d'une variable indépendante."),
    ("corrélation", "Méthodologie", "Lien statistique entre deux variables, sans causalité automatique."),
    ("causalité", "Méthodologie", "Relation dans laquelle une variable produit un effet sur une autre."),
    ("validité", "Méthodologie", "Degré auquel une mesure ou une expérience évalue bien ce qu'elle prétend évaluer."),
    ("fiabilité", "Méthodologie", "Degré de reproductibilité ou de stabilité d'une mesure."),
    ("échantillon", "Méthodologie", "Sous-ensemble d'une population retenu pour une étude."),
)

# Racines larges, mais les decisions restent conservatrices : un mot isolé ne
# suffit pas à supprimer une entrée inconnue.
MOTS_PSYCHO = (
    "psycholog", "psychanal", "psychopath", "psychiatr", "psychique",
    "mental", "neuro", "cogniti", "comportement", "behavior", "apprentissage",
    "conditionnement", "memoire", "mnes", "perception", "sensation", "emotion",
    "motivation", "personnalite", "identite", "developpement", "socialisation",
    "therapie", "sante mentale", "trouble", "syndrome", "diagnostic", "clinique",
    "synapse", "neurone", "neuronal", "neurotransmetteur", "dopamine",
    "serotonine", "cortical", "cerebral", "cerveau", "hemisphere", "amygdale",
    "hippocampe", "cortex", "attachement", "conformisme", "obéissance",
    "attitude", "groupe", "variable", "correlation", "causalite", "validite",
    "fiabilite", "echantillon", "stimulus", "reponse", "stress", "trauma",
    "coping", "suicide", "violence", "agressiv", "dangereus", "schizophrenie",
    "depression", "anxiete", "psychose", "nevrose", "freud", "lacan",
    "jung", "adler", "pavlov", "skinner", "watson", "wundt", "piaget",
    "vygotsky", "bandura", "thorndike", "maslow", "rogers", "beck",
    "william james", "dolto", "ebbinghaus", "bowlby", "ainworth", "vygotsky",
)

# Domaines suffisamment marqués pour proposer une exclusion, jamais pour
# supprimer sans révision humaine.
MOTS_HORS_SUJET = (
    "cuisine", "culinaire", "recette", "ingredient", "gastronom", "football",
    "rugby", "basket", "tennis", "voiture", "automobile", "mechanique",
    "bourse", "banque", "impot", "finance", "naturalisme", "transformisme",
    "naturaliste", "zoologie", "botanique", "geologie", "paleontologie",
    "darwin", "lamarck", "buffon", "cuivier", "wallace",
)
MARQUEURS_FORTS_HORS_SUJET = {
    "cuisine", "recette", "ingredient", "football", "voiture", "automobile",
    "naturalisme", "transformisme", "naturaliste", "darwin", "lamarck",
    "buffon", "cuivier", "wallace",
}

RE_URL = re.compile(r"https?://|www\.|\.(?:jpe?g|png|gif|bmp|pdf|docx?|mp4?)\b", re.I)
RE_ARTIFACT_DEBUT = re.compile(
    r"^(?:adapt[ée]?\s+de|source|d[èe]apr[èe]s|image|figure|sch[ée]ma|"
    r"tableau|graphique|photo|par\s+exemple|exempli\s+gratia)\b", re.I)
RE_TERME_CREUX = re.compile(
    r"^(?:individus?|patients?|participants?|sujets?|exemples?|objectifs?|"
    r"cas|gens|personnes|remarques?|notes?|questions?|r[ée]ponses?)"
    r"\s*(?:n[o°]?\s*)?\d*\s*$", re.I)
RE_TERME_TROP_COUPÉ = re.compile(
    r"\S+\s+(?:à|aux|a|de|du|des|la|le|les|l'|d'|en|sur|pour|par|et|chez|dans|ou)$",
    re.I)
TERMES_ARTIFACTS = {
    "definition", "terme", "auteur", "courant", "theorie", "modele", "suite",
    "introduction", "conclusion", "bibliographie", "references", "plan",
    "sommaire", "objectifs", "prerequis", "a retenir", "points cles",
    "points importants", "par exemple", "exempli gratia", "anglophones",
}


def sans_accents(texte):
    return "".join(c for c in unicodedata.normalize(
        "NFKD", (texte or "").lower()) if not unicodedata.combining(c))


def normaliser(texte):
    """Normalise un terme pour les comparaisons Exactes et adaptatives."""
    texte = sans_accents(texte).casefold()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", texte).split())


def profil_par_defaut():
    """Construit un profil neuf à partir du lexique et des auteurs classiques."""
    termes = {}
    for terme, ue, definition in LEXIQUE_TERMS:
        termes[normaliser(terme)] = {
            "ue": ue, "definition": definition, "origine": "lexique",
            "confidence": 70,
        }
    auteurs, courants = {}, {}
    try:
        # Import lazy pour éviter un cycle avec analyser_cours, qui utilise
        # lui-même ce module pour filtrer ses résultats.
        from analyser_cours import AUTEURS_CONNUS, COURANTS
        for nom in AUTEURS_CONNUS:
            auteurs[normaliser(nom)] = "Histoire de la psychologie"
        for libelle, _motif in COURANTS:
            courants[normaliser(libelle)] = "Courants"
    except Exception:
        pass
    return {"termes": termes, "auteurs": auteurs, "courants": courants,
            "exclusions": {}}


def _est_artifact(terme, definition=""):
    terme_n = normaliser(terme)
    detail_n = normaliser(definition)
    if not terme_n and not detail_n:
        return False
    if RE_URL.search(terme or "") or RE_URL.search(definition or ""):
        return True
    if RE_ARTIFACT_DEBUT.match((terme or "").strip()):
        return True
    if RE_TERME_CREUX.match((terme or "").strip()):
        return True
    if terme_n in TERMES_ARTIFACTS:
        return True
    if RE_TERME_TROP_COUPÉ.search((terme or "").strip()):
        return True
    brut = (terme or "").strip()
    if len(brut) >= 8 and brut.isupper() and not any(c.islower() for c in brut):
        return True
    return False


def _ue_de_profil(cle, profil):
    for groupe in ("termes", "auteurs", "courants"):
        entree = (profil.get(groupe) or {}).get(cle)
        if isinstance(entree, dict) and entree.get("ue"):
            return entree["ue"]
        if isinstance(entree, str) and entree:
            return entree
    return "Général"


def classer_entree(terme, definition="", profil=None, type_entree="definition",
                   cle=None):
    """Classe un terme sans jamais supprimer quoi que ce soit.

    Catégories : ``important``, ``a_verifier``, ``hors_sujet``, ``artifact``.
    Les termes inconnus ou ambigus sont volontairement``a_verifier``.
    """
    if isinstance(terme, dict):
        entree = terme
        cle = cle or entree.get("terme") or entree.get("nom") or ""
        definition = entree.get("definition") or entree.get("contribution") or ""
        terme = cle
        type_entree = "auteur" if type_entree == "auteur" else entree.get(
            "type", type_entree)
    terme = (terme or "").strip()
    definition = (definition or "").strip()
    profil = profil if profil is not None else profil_par_defaut()
    cle = normaliser(cle or terme)
    terme_n = normaliser(terme)
    detail_n = normaliser(definition)
    texte_n = normaliser(f"{terme} {definition}")

    if _est_artifact(terme, definition):
        return {"categorie": "artifact", "score": -100, "ue": "Général",
                "raison": "Artefact de extraction ou ligne technique."}

    exclusions = profil.get("exclusions") or {}
    if cle in exclusions:
        return {"categorie": "hors_sujet", "score": -90,
                "ue": _ue_de_profil(cle, profil),
                "raison": "Entrée exclue par une correction de l'Encyclo."}

    score = 0
    indices = []
    entree = (profil.get("termes") or {}).get(cle)
    if isinstance(entree, dict) and entree.get("validation") == "utilisateur":
        return {"categorie": "important", "score": 100,
                "ue": entree.get("ue") or "Général",
                "raison": "Entrée validée et conservée par l'utilisateur."}
    if entree:
        if isinstance(entree, dict) and entree.get("origine") == "lexique":
            score += 55 + min(25, int(entree.get("confidence", 0)))
        else:
            # Une entrée brute de l'Encyclo est un indice, pas une validation :
            # elle ne doit pas masquer un domaine clairement hors sujet.
            score += 25 + min(20, int(entree.get("confidence", 0))
                              if isinstance(entree, dict) else 0)
        indices.append("lexique/Encyclo")
    if cle in (profil.get("auteurs") or {}):
        auteur = (profil.get("auteurs") or {}).get(cle)
        if isinstance(auteur, dict) and auteur.get("origine") == "encyclo":
            score += 25
        else:
            score += 45
        indices.append("auteur psychologique")
    if cle in (profil.get("courants") or {}):
        score += 40
        indices.append("courant psychologique")

    racines_terme = [r for r in MOTS_PSYCHO if normaliser(r) in terme_n]
    racines_detail = [r for r in MOTS_PSYCHO if normaliser(r) in detail_n]
    score += min(30, 12 * len(racines_terme))
    score += min(24, 8 * len(racines_detail))
    if racines_terme or racines_detail:
        indices.append("vocabulaire psychologique")

    hors_sujet = [m for m in MOTS_HORS_SUJET if normaliser(m) in texte_n]
    forts = [m for m in hors_sujet if m in MARQUEURS_FORTS_HORS_SUJET]
    score -= 35 * len(hors_sujet) + (20 if forts else 0)
    if hors_sujet:
        indices.append("domaine étranger : " + ", ".join(hors_sujet[:3]))

    if score >= 45:
        categorie = "important"
        raison = "Notion reconnue : " + ", ".join(indices[:3])
    elif score <= -25:
        categorie = "hors_sujet"
        raison = "Contenu clairement étranger à la psychologie."
    else:
        categorie = "a_verifier"
        raison = "Terme ambigu ou non référencé : à conserver pour vérification."
    return {"categorie": categorie, "score": score,
            "ue": _ue_de_profil(cle, profil), "raison": raison,
            "type": type_entree}


def filtrer_section(sec, profil=None):
    """Filtre les lignes/listes d'une section et retourne ``(section, exclusions)``.

    Les paragraphes et blocs d'attention ne sont pas altérés : une phrase de
    cours peut être importante même si elle ne contient pas de terme reconnaître.
    """
    profil = profil if profil is not None else profil_par_defaut()
    exclusions = []
    type_r = sec.get("type", "texte")
    if type_r == "liste":
        conserves = []
        for item in sec.get("items", []):
            if isinstance(item, dict):
                terme = item.get("terme", "")
                detail = item.get("detail", "")
            else:
                terme, detail = str(item), ""
            decision = classer_entree(terme, detail, profil)
            if decision["categorie"] in ("hors_sujet", "artifact"):
                exclusions.append({"terme": terme, **decision})
            else:
                conserves.append(item)
        sec["items"] = conserves
    elif type_r == "table":
        conserves = []
        for ligne in sec.get("lignes", []):
            if not isinstance(ligne, (list, tuple)):
                ligne = [ligne]
            terme = ligne[0] if ligne else ""
            detail = " ".join(str(c) for c in ligne[1:] if c is not None)
            decision = classer_entree(terme, detail, profil)
            if decision["categorie"] in ("hors_sujet", "artifact"):
                exclusions.append({"terme": terme, **decision})
            else:
                conserves.append(ligne)
        sec["lignes"] = conserves
    return sec, exclusions


def definition_connue(terme, profil=None):
    """Retourne une définition du lexique/Encyclo si le terme est exact.

    La définition concise enrichie depuis Wikipédia est privilégiée pour les
    fiches ; à défaut, la définition longue du glossaire est utilisée.
    """
    profil = profil if profil is not None else profil_par_defaut()
    entree = (profil.get("termes") or {}).get(normaliser(terme))
    if isinstance(entree, dict):
        return (entree.get("definition_concise") or ""
                or entree.get("definition") or "")
    return ""
