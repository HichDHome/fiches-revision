# -*- coding: utf-8 -*-
"""Analyse d'un texte de cours extrait (PDF) : repère les notions,
définitions, théories, auteurs et courants de psychologie.

Retourne un dict de listes, sans prétendre à l'exhaustivité :
l'interface laisse ensuite l'utilisateur éditer les sections avant
génération. Les listes sont dédupliquées en conservant l'ordre.
"""

import re
import unicodedata

# Auteurs classiques de psychologie (complété par la mémoire de l'utilisateur)
AUTEURS_CONNUS = [
    "Freud", "Jung", "Adler", "Pavlov", "Skinner", "Watson", "Thorndike",
    "Piaget", "Vygotsky", "Binet", "Wundt", "William James", "Ebbinghaus",
    "Charcot", "Janet", "Claparède", "Wallon", "Bruner", "Erikson",
    "Maslow", "Rogers", "Festinger", "Bandura", "Köhler", "Koffka",
    "Wertheimer", "Lewin", "Neisser", "Beck", "Galton", "Spearman",
    "Cattell", "Tolman", "Hull", "Bowlby", "Ainsworth", "Lorenz",
    "Anna Freud", "Melanie Klein", "Winnicott", "Lacan", "Dolto",
    "Ferenczi", "Rank", "Sullivan", "Fromm", "Horney", "Ebbinghaus",
    "Bartlett", "Brunswik", "Murray", "Allport", "Cattell", "Eysenck",
    "Mischel", "Kagan", "Stern", "Trevarthen", "Deci", "Ryan",
    # psychiatrie / sociologie (histoire de la psychologie)
    "Pinel", "Esquirol", "Kraepelin", "Bleuler", "Morel", "Magnan",
    "Durkheim", "Ribot", "Bernheim", "Clérambault", "Sérieux",
    "Capgras", "Kretschmer", "Schneider", "Jaspers", "Binswanger",
]

COURANTS = [
    ("béhaviorisme", r"b[ée]haviou?risme"),
    ("behaviorisme", r"behaviou?risme"),
    ("cognitivisme", r"cognitivisme"),
    ("psychanalyse", r"psychanalyse"),
    ("structuralisme", r"structuralisme"),
    ("fonctionnalisme", r"fonctionnalisme"),
    ("gestalt / théorie de la forme", r"gestaltheorie|gestalt\s*th[ée]orie|th[ée]orie\s+de\s+la\s+forme"),
    ("humanisme", r"humanisme"),
    ("constructivisme", r"constructivisme"),
    ("socioconstructivisme", r"socioconstructivisme"),
    ("connexionnisme", r"connexionnisme"),
    ("phénoménologie", r"ph[ée]nom[ée]nologie"),
    ("cognitivo-comportemental (TCC)", r"th[ée]rapie\s+cognitivo[\s-]comportementale|TCC"),
    ("éclectisme", r"[ée]clectisme"),
    ("natifisme / innéisme", r"inn[ée]isme|natifisme|nativisme"),
    ("empirisme", r"empirisme"),
    ("maturationnisme", r"maturationnisme"),
    ("psychologie du développement", r"psychologie\s+du\s+d[ée]veloppement"),
    ("psychologie cognitive", r"psychologie\s+cognitive"),
    ("psychologie sociale", r"psychologie\s+sociale"),
    ("psychophysique", r"psychophysique"),
    ("psychothérapie institutionnelle", r"psychoth[ée]rapie\s+institutionnelle"),
]

RE_DEFINITION = re.compile(
    r"^\s*(?:[-•*–]\s*)?"
    r"(?P<terme>[A-ZÀ-ÿ][\wÀ-ÿ'’()\- ]{2,60}?)"
    r"\s*(?::|—|–|\s+-\s+|\|)\s*(?P<def>.{15,400})\s*$")
# Définition en prose : « Un délire est une interprétation erronée… »
RE_DEFINITION_EST = re.compile(
    r"^\s*(?:[-•*–]\s*)?(?:Un|Une|Le|La|Les|L')\s+"
    r"(?P<terme>[a-zà-ÿ][\wÀ-ÿ'’()\- ]{2,60}?)"
    r"\s+est\s+(?:un|une|le|la|l'|du|de la|de l')\s+"
    r"(?P<def>.{15,300})\s*$")
# titres de CM / pages, à exclure des définitions
RE_TITRE_CM = re.compile(r"^(?:cm|cours|chapitre|partie|seance|séance)\s*"
                         r"[\d¹²³°#]?", re.IGNORECASE)
# pseudo-termes génériques des diapositives (« Individu 1 », « Exemple »…)
RE_TERME_CREUX = re.compile(
    r"^(?:individus?|patients?|participants?|sujets?|exemples?|objectifs?|"
    r"cas|gens|personnes|remarques?|notes?|questions?|reponses?|réponses?)"
    r"\s*(?:n[o°]?\s*)?\d*\s*$", re.IGNORECASE)
# terme seul (sans définition) : puce ou ligne courte non prose
RE_PUCE_TERME = re.compile(r"^\s*[▸•*\-]\s+")
RE_TERME_SEUL = re.compile(
    r"^\s*(?:[▸•*\-]\s+)?(?P<terme>[A-ZÀ-ÿ][\wÀ-ÿ'’()\- ]{1,60}?)\s*$")
# URLs, pièces jointes et références : jamais des termes de cours
RE_URL = re.compile(
    r"https?://|www\.|\.(?:jpe?g|png|gif|pdf|docx?|mp4?)", re.IGNORECASE)
# légendes de figures et mentions de source
RE_LEGENDE = re.compile(
    r"^(?:adapt[ée]?\s+de|source|d[èe]apr[èe]s|image|figure|sch[ée]ma|"
    r"tableau|graphique|photo)\b", re.IGNORECASE)
# titres de sections de cours, pas des notions ni des définitions
RE_TITRE_SECTION = re.compile(
    r"^(?:introduction|conclusion|bibliographie|references|références|plan|"
    r"sommaire|objectifs?|pr[ée]requis|introduction g[ée]n[ée]rale|"
    r"conclusion g[ée]n[ée]rale|en recherche|[aà] retenir|"
    r"points? cl[ée]s?|points? importants?)$", re.IGNORECASE)
# n° de CM / séance / chapitre (texte ou nom de fichier)
RE_NUM_CM = re.compile(
    r"\b(?:cm|cours|s[ée]ance|chapitre|chap)\s*(?:n[o°]?\s*)?(\d{1,2})"
    r"(?![0-9A-Za-zÀ-ÿ])", re.IGNORECASE)
# lignes institutionnelles : jamais un titre de cours
RE_INSTITUTION = re.compile(
    r"universit|facult[ée]|d[ée]partement|licence|master\s|l\d\s|s\d\b|"
    r"ann[ée]e\s+acad|semestre|ufr|ens\b", re.IGNORECASE)
# mots vides ignorés dans les noms d'UE pour le scoring
_MOTS_UE_IGNORE = {"de", "du", "des", "la", "le", "les", "et", "à", "aux"}


def detecter_en_tete(texte, nom_fichier="", ues=()):
    """Devine l'en-tête de la fiche depuis le texte extrait (et le nom
    du PDF) : n° de CM, titre, sous-titre et UE la plus probable.

    Retourne un dict ; chaque clé peut être absente ou None si rien
    n'a été reconnu — l'interface ne remplit que les champs vides.
    """
    # ignore les bandeaux « ===== fichier ===== » des documents regroupés
    lignes = [l.strip() for l in texte.splitlines()
              if l.strip() and not l.strip().startswith("=====")][:40]
    texte_n = _sans_accents(texte.lower())

    en_tete = {}

    # --- n° de CM (texte, puis nom de fichier en repli)
    for l in lignes[:15]:
        m = RE_NUM_CM.search(l)
        if m:
            en_tete["numero"] = m.group(1)
            break
    if "numero" not in en_tete and nom_fichier:
        m = RE_NUM_CM.search(_sans_accents(nom_fichier))
        if m:
            en_tete["numero"] = m.group(1)

    # --- UE : score = occurrences des mots de chaque UE connue
    # (accords pluriel/singulier tolérés, titre de la fiche pondéré x3)
    meilleure, meilleur_score = None, 0
    lignes_tete = _sans_accents(
        " ".join(texte.splitlines()[:6]).lower())
    for ue in ues or ():
        mots = [w for w in re.findall(r"[a-zéèêàâîôûùç]{3,}",
                                      _sans_accents(str(ue).lower()))
                if w not in _MOTS_UE_IGNORE and w != "general"]
        if not mots:
            continue
        score = 0
        for w in mots:
            tige = re.escape(w[:-1] if w.endswith("s") else w)
            motif = r"\b" + tige + r"s?\b"
            score += len(re.findall(motif, texte_n))
            # les mots de l'UE présents dans le titre pèsent plus lourd
            score += 3 * len(re.findall(motif,
                                        _sans_accents(lignes_tete)))
        if score > meilleur_score:
            meilleure, meilleur_score = str(ue), score
    if meilleure and meilleur_score >= 2:
        en_tete["ue"] = meilleure

    # --- titre / sous-titre : premières lignes « en-tête » plausibles
    candidates, reserve = [], []
    for l in lignes:
        if len(l) < 8 or len(l) > 90:
            continue
        if RE_NUM_CM.fullmatch(l) or re.fullmatch(r"[\d\s\.\-/]+", l):
            continue
        if RE_INSTITUTION.search(l) or "@" in l:
            reserve.append(l)
            continue
        # titre coupé sur deux lignes : « … à la » + « psychologie »
        if candidates and re.search(r"\S+\s+(?:à|aux|a|de|du|des|la|le|les|"
                                    r"l'|d'|en|sur|pour|par|et|chez|dans)$",
                                    candidates[-1], re.I) \
                and len(candidates[-1]) + len(l) <= 90:
            candidates[-1] += " " + l
            continue
        candidates.append(l)
        if len(candidates) >= 2:
            break
    if not candidates and reserve:
        candidates = reserve[:2]
    if candidates:
        titre = candidates[0]
        # évite « Statistiques — CM 4 » si le n° est déjà extrait
        if en_tete.get("numero"):
            titre = re.sub(
                r"\s*[—–-]+\s*(?:cm|cours|s[ée]ance|chapitre)\s*"
                r"(?:n[o°]?\s*)?\d{1,2}\s*$", "", titre, flags=re.I).strip()
        if titre:
            en_tete["titre"] = titre
        if len(candidates) > 1:
            en_tete["sous_titre"] = candidates[1]
    return en_tete
RE_NOTION = re.compile(
    r"\b(?:notions?|concepts?)\s+(?:de la|du|des|de l'|d'|de)\s*"
    r"([A-ZÀ-ÿa-zà-ÿ][\wÀ-ÿ'’\-]*(?:\s+[\wÀ-ÿ'’\-]+){0,3})",
    re.UNICODE | re.IGNORECASE)
RE_THEORIE = re.compile(
    r"\b(?:th[ée]ories?|lois?|mod[èe]les?|effets?|"
    r"principes?|stades?)\s+(?:de la|du|des|de l'|d'|de)\s*"
    r"([A-ZÀ-ÿa-zà-ÿ][\wÀ-ÿ'’\-]*(?:\s+[\wÀ-ÿ'’\-]+){0,3})",
    re.UNICODE | re.IGNORECASE)

# mots trop vides pour constituer une notion/théorie à eux seuls
_MOTS_CREUX = {
    "la", "le", "les", "un", "une", "des", "du", "cette", "ce", "ces",
    "son", "sa", "ses", "leur", "leurs", "plusieurs", "chaque", "tout",
    "toute", "tous", "toutes", "même", "autre", "autres", "nouveau",
}
# mots de liaison à retirer en fin de capture
_LIAISONS_FIN = {
    "chez", "et", "ou", "de", "du", "des", "la", "le", "les", "un", "une",
    "à", "aux", "au", "dans", "sur", "pour", "par", "avec", "en", "sous",
    "entre", "vers", "dont", "que", "qui",
}


def _nettoyer_capture(s):
    mots = s.strip(" ,.;:").split()
    while mots and mots[-1].lower() in _LIAISONS_FIN:
        mots.pop()
    if not mots or mots[-1].lower() in _MOTS_CREUX:
        return None
    return mots[0][0].upper() + mots[0][1:] + (
        " " + " ".join(mots[1:]) if len(mots) > 1 else "")


def _nettoyer_terme(t):
    """Nettoie un terme extrait d'un PDF : espaces doubles, deux-points
    finaux et mots coupés en fin de ligne (« Neurotransmetteur s »)."""
    t = re.sub(r"\s+", " ", (t or "").strip().strip(" :;"))
    t = re.sub(r"\s+([a-zà-ÿ])$", r"\1", t)
    return t


def _terme_exploitable(terme, ligne=""):
    """Filtre les faux termes : URLs, légendes, titres de sections."""
    if not terme or len(terme) < 2 or len(terme) > 60:
        return False
    if RE_URL.search(ligne or terme):
        return False
    if RE_LEGENDE.match(terme) or RE_TITRE_SECTION.match(terme):
        return False
    if RE_TITRE_CM.match(terme) or RE_TERME_CREUX.match(terme):
        return False
    return True

MAX_PAR_CATEGORIE = 40


def _sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))


def _dedupe(seq):
    vus, res = set(), []
    for x in seq:
        cle = _sans_accents((x[0] if isinstance(x, tuple) else x).casefold())
        if cle not in vus and len(cle) > 2:
            vus.add(cle)
            res.append(x)
    return res


def analyser(texte, auteurs_supplementaires=(), auteurs_defaut=None, profil=None):
    """auteurs_defaut : None = liste psychologie intégrée ; liste vide []
    = n'utiliser que les auteurs appris (appli générique).

    `profil` peut contenir le lexique et l'apprentissage de l'Encyclo. Les
    termes ambigus sont conservés ; seuls les artefacts et les contenus
    clairement hors sujet sont écartés.
    """
    """Retourne {'notions': [...], 'definitions': [(terme, def)],
    'theories': [...], 'auteurs': [...], 'courants': [...]}."""
    texte_n = _sans_accents(texte.lower())
    definitions, notions, theories = [], [], []
    termes_seuls = []

    for ligne in texte.splitlines():
        m = RE_DEFINITION.match(ligne)
        if not m:
            m2 = RE_DEFINITION_EST.match(ligne.strip())
            if m2:
                terme = _nettoyer_terme(m2.group("terme"))
                terme = terme[0].upper() + terme[1:]
                d = re.sub(r"\s+", " ", m2.group("def").strip())
                if len(d) >= 15 and _terme_exploitable(terme, ligne):
                    definitions.append((terme, d))
            continue
        terme = _nettoyer_terme(m.group("terme"))
        d = re.sub(r"\s+", " ", m.group("def").strip())
        # En-têtes de tableaux Word (« Terme | Définition / repère »).
        norm_terme = _sans_accents(terme).lower()
        norm_def = _sans_accents(d).lower()
        if "|" in ligne and norm_terme in {
                "terme", "donnee", "danger", "element", "auteur",
                "theorie", "courant"} and any(
                mot in norm_def for mot in (
                    "definition", "element", "consequence", "contenu",
                    "apport", "objet", "figure", "repere")):
            continue
        # filtre les faux positifs (titre de page, ligne de tableau,
        # URL, légende, titre de section)
        if len(d) >= 15 and _terme_exploitable(terme, ligne):
            definitions.append((terme, d))

    # Termes présents sans définition dans le document : on les ajoute
    # quand même à la fiche (définition vide, à compléter ensuite).
    for ligne in texte.splitlines():
        brut = ligne.strip()
        if not brut or brut.startswith("====="):
            continue
        est_puce = bool(RE_PUCE_TERME.match(brut))
        bas = brut.lower()
        if not est_puce and (" est " in bas or " sont " in bas
                             or len(brut) > 50):
            continue
        m = RE_TERME_SEUL.match(brut)
        if not m:
            continue
        terme = _nettoyer_terme(m.group("terme"))
        if not _terme_exploitable(terme, ligne):
            continue
        if re.search(r"[.!?;:,]$", terme):
            continue
        termes_seuls.append(terme)

    for m in RE_NOTION.finditer(texte):
        n = _nettoyer_capture(m.group(1))
        if n:
            n = _nettoyer_terme(re.split(r"\s+UE\s+", n)[0])
            if _terme_exploitable(n):
                notions.append(n)
    for m in RE_THEORIE.finditer(texte):
        t = _nettoyer_capture(m.group(1))
        if t:
            t = _nettoyer_terme(re.split(r"\s+UE\s+", t)[0])
            if _terme_exploitable(t):
                theories.append(t)

    auteurs = []
    for nom in list(auteurs_defaut if auteurs_defaut is not None
                    else AUTEURS_CONNUS) + list(auteurs_supplementaires):
        motif = r"\b" + re.escape(_sans_accents(nom.lower())) + r"\b"
        if re.search(motif, texte_n):
            auteurs.append(nom)

    courants = []
    for libelle, motif in COURANTS:
        if re.search(motif, texte_n):
            courants.append(libelle)

    resultat = {
        "notions": _dedupe(notions),
        "definitions": _dedupe(definitions),
        "termes": _dedupe(termes_seuls),
        "theories": _dedupe(theories),
        "auteurs": _dedupe(auteurs),
        "courants": _dedupe(courants),
    }

    # Couche de connaissances : le profil par défaut contient le lexique ;
    # l'application passe aussi le profil adaptatif de l'Encyclo.
    import psychologie
    profil = profil if profil is not None else psychologie.profil_par_defaut()
    decisions = []
    for categorie in ("definitions", "notions", "termes", "theories",
                      "auteurs", "courants"):
        conserves = []
        for item in resultat[categorie]:
            if isinstance(item, dict):
                terme = item.get("terme", "")
                detail = item.get("definition") or item.get("detail") or ""
            elif isinstance(item, (tuple, list)) and len(item) >= 2:
                terme, detail = item[0], item[1]
            else:
                terme, detail = item, ""
            decision = psychologie.classer_entree(terme, detail, profil)
            decisions.append({"source": categorie, "terme": terme, **decision})
            if decision["categorie"] not in ("hors_sujet", "artifact"):
                conserves.append(item)
        resultat[categorie] = conserves

    # Priorise les notions et définitions reconnues, en conservant l'ordre du
    # document pour les scores égaux. Les autres catégories gardent leur ordre.
    def priorite(item):
        if isinstance(item, dict):
            terme = item.get("terme", "")
            detail = item.get("definition") or item.get("detail") or ""
        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            terme, detail = item[0], item[1]
        else:
            terme, detail = item, ""
        return -psychologie.classer_entree(terme, detail, profil)["score"]

    for categorie in ("definitions", "notions", "termes"):
        resultat[categorie] = sorted(resultat[categorie], key=priorite)
    for categorie in resultat:
        if categorie in ("decisions", "exclusions"):
            continue
        resultat[categorie] = resultat[categorie][:MAX_PAR_CATEGORIE]
    resultat["decisions"] = decisions
    resultat["exclusions"] = [
        d for d in decisions if d["categorie"] in ("hors_sujet", "artifact")]
    return resultat


if __name__ == "__main__":
    demo = """Histoire de la psychologie
Wundt : fondateur du premier laboratoire de psychologie en 1879.
Pavlov — conditionnement classique chez le chien.
La théorie de l'évolution influence le fonctionnalisme.
Le béhaviorisme de Skinner et le constructivisme de Piaget.
Notion de zone proximale de développement chez Vygotsky.
"""
    import json
    print(json.dumps(analyser(demo), ensure_ascii=False, indent=2))
