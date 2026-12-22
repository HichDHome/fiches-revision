# -*- coding: utf-8 -*-
"""Wikipédia : résumé d'article et suggestions quand l'article exact
n'existe pas.

- ``resume(titre)`` : résumé REST de l'article (avec retries anti-429) ;
- ``rechercher_articles(terme)`` : recherche plein texte Wikipédia et
  retourne les articles les plus pertinents [(titre, extrait_court)].

Module partagé, sans dépendance à une interface graphique.
"""
import html
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

_UA = {"User-Agent": "Fiches-RevisionPanel/1.0 (glossaire local, usage personnel)"}


def _portail_active():
    """Le portail est activé par le lanceur de l'application.

    Les tests headless et les appels CLI historiques conservent ainsi leur
    comportement sans réseau supplémentaire, sauf si ``FICHES_PORTAIL=1``.
    """
    return os.environ.get("FICHES_PORTAIL", "").lower() in {
        "1", "true", "oui", "yes"}


# Indice de discipline pour éviter d'injecter dans une fiche de psychologie
# un article Wikipédia totalement étranger au sujet. Les racines couvrent
# aussi les formes fléchies et les accents.
_MOTS_PSYCHO = (
    "psycholog", "psychanal", "psychopath", "psychiatr", "psychique",
    "neuro", "cogniti", "comportement", "behavior", "apprentissage",
    "conditionnement", "memoire", "perception", "emotion", "personnalite",
    "developpement", "therapie", "sante mentale", "trouble mental",
    "clinique", "synapse", "neurone", "neuronal", "neurotransmetteur",
    "dopamine", "serotonine", "cortical", "cerebral", "cerveau",
    "hemisphere", "freud", "jung", "adler", "pavlov", "skinner",
    "watson", "wundt", "piaget", "vygotsky", "bandura", "thorndike",
    "maslow", "rogers", "beck", "william james", "lacan", "dolto",
)


def _sans_accents(texte):
    return "".join(c for c in unicodedata.normalize("NFKD", texte.lower())
                   if not unicodedata.combining(c))


def est_lien_psychologie(titre, extrait=""):
    """True si le titre ou l'extrait renvoie à la psychologie.

    Le filtre est volontairement large (neurosciences, cognition,
    comportement, psychopathologie et biographies d'auteurs) pour ne pas
    rejeter les termes valides d'un cours de psychologie.
    """
    texte = _sans_accents(f"{titre or ''} {extrait or ''}")
    return bool(texte.strip()) and any(mot in texte for mot in _MOTS_PSYCHO)


def _get_json(url):
    """GET JSON avec 3 essais en cas de 429 de Wikipédia."""
    pause = 4.0
    for essai in range(3):
        try:
            req = urllib.request.Request(url, headers=_UA)
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or essai == 2:
                raise
            time.sleep(pause)
            pause *= 2
    raise RuntimeError("Wikipédia inaccessible")


def est_erreur_reseau(exc):
    """True si l'exception vient du réseau (pas d'un article introuvable)."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code != 404
    return isinstance(exc, urllib.error.URLError)


def _resume_exact(titre):
    slug = urllib.parse.quote(titre.strip().replace(" ", "_"))
    d = _get_json("https://fr.wikipedia.org/api/rest_v1/page/summary/"
                  + slug + "?redirect=true")
    titre_canonique = d.get("title") or titre
    extrait = (d.get("extract") or "").strip()
    if not est_lien_psychologie(titre_canonique, extrait):
        raise ValueError("article hors sujet psychologie")
    return titre_canonique, extrait


def resume(titre):
    """Retourne un résumé psychologie, avec repli sur le Portail si activé.

    L'article exact reste priorisé. Si lui est introuvable ou hors sujet et
    que ``FICHES_PORTAIL=1``, le Portail:Psychologie est consulté avant de
    signaler l'échec. Les tests et appels sans cette variable gardent le
    comportement historique.

    Le résumé est mis en cache à l'illimité : une fiche complétée deux fois
    ne refait pas d'appel réseau pour le même terme.
    """
    try:
        import cache_recherche
        en_cache = cache_recherche.get_resume(titre)
        if en_cache:
            return en_cache
    except Exception:
        pass       # le cache est un appoint, jamais un bloqueur
    try:
        resultat = _resume_exact(titre)
    except Exception:
        if _portail_active():
            try:
                from wikipedia_portail import resume_depuis_portail
                resultat = resume_depuis_portail(titre)
            except Exception:
                pass
            else:
                try:
                    import cache_recherche
                    cache_recherche.set_resume(titre, resultat)
                except Exception:
                    pass
                return resultat
        raise
    try:
        import cache_recherche
        cache_recherche.set_resume(titre, resultat)
    except Exception:
        pass
    return resultat


def analyser_biographie(texte):
    """Détecte une biographie Wikipédia (naissance/mort).

    Retourne (suffixe_annees, texte_sans_dates) :
    - suffixe_annees : None si le texte n'est pas une biographie avec
      une année exploitable, sinon « (1832-1920) », « (1960-) »… ;
    - texte_sans_dates : le texte avec les clauses de naissance/mort
      retirées (les années vont dans le titre de la ligne).
    """
    if not texte:
        return None, texte
    naiss = mort = None
    m = re.search(r"\(\s*(\d{4})\s*-\s*(\d{4})\s*\)", texte)
    if m:
        naiss, mort = m.group(1), m.group(2)
    else:
        m = re.search(r"\bné\b[^.]*?\b(\d{4})\b", texte, re.I)
        if m:
            naiss = m.group(1)
        m = re.search(r"\bmort\b[^.]*?\b(\d{4})\b", texte, re.I)
        if m:
            mort = m.group(1)
    if not naiss and not mort:
        return None, texte
    if naiss and mort:
        suffixe = f"({naiss}-{mort})"
    elif naiss:
        suffixe = f"({naiss}-)"
    else:
        suffixe = f"(-{mort})"

    t = texte
    t = re.sub(r"\(\s*\d{4}\s*-\s*\d{4}\s*\)", "", t, count=1)
    # clauses « né … et mort … », « né … » puis « mort … » avant « est »
    t = re.sub(r",?\s+né\b[^.]*?(?=(?: et |, )?mort\b)", "", t,
               count=1, flags=re.I)
    t = re.sub(r",?\s+né\b[^.]*?(?=,?\s*est\b)", "", t,
               count=1, flags=re.I)
    t = re.sub(r",?\s+(?:et\s+)?mort\b[^.]*?(?=,?\s*est\b)", "", t,
               count=1, flags=re.I)
    t = re.sub(r",\s+(?=est\b)", " ", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    return suffixe, t


def titre_depuis_lien(texte):
    """Extrait le titre d'un article à partir d'un lien Wikipédia.

    Accepte les URL /wiki/Titre, /w/index.php?title=Titre, avec ou sans
    https, et aussi un titre brut collé tel quel. Retourne "" si le lien
    n'est pas exploitable.
    """
    t = (texte or "").strip()
    if not t:
        return ""
    if "wikipedia.org" not in t.lower():
        return t if "://" not in t else ""
    if "://" not in t:
        t = "https://" + t
    try:
        parsed = urllib.parse.urlparse(t)
    except Exception:
        return ""
    if parsed.path.startswith("/wiki/"):
        titre = parsed.path[len("/wiki/"):]
    else:
        titre = (urllib.parse.parse_qs(parsed.query).get("title") or [""])[0]
    return urllib.parse.unquote(titre).replace("_", " ").strip()


def _repli_portail(terme, limite):
    if not _portail_active():
        return []
    try:
        from wikipedia_portail import rechercher_dans_portail
        return [(a["titre"], a["texte"])
                for a in rechercher_dans_portail(terme, limite=limite)
                if est_lien_psychologie(a["titre"], a["texte"])]
    except Exception:
        return []


def rechercher_articles(terme, limite=5):
    """Suggestions Wikipédia orientées psychologie pour un terme.

    La recherche classique est priorisée. Si elle ne donne rien et que le
    Portail est activé, les articles du ``Portail:Psychologie`` sont utilisés
    comme seconde source, toujours filtrés par pertinence.

    Les suggestions sont mises en cache à l'illimité pour ne pas refaire
    d'appels réseau à chaque complétion de fiche.
    """
    terme = (terme or "").strip()
    try:
        import cache_recherche
        en_cache = cache_recherche.get_articles(terme, limite)
        if en_cache is not None:
            return [tuple(s) for s in en_cache]
    except Exception:
        pass       # le cache est un appoint, jamais un bloqueur
    requete = terme
    if terme and "psycholog" not in _sans_accents(terme):
        requete = f"{terme} psychologie"
    q = urllib.parse.urlencode({
        "action": "query", "list": "search", "srsearch": requete,
        "format": "json", "srlimit": max(limite * 3, limite), "utf8": 1})
    try:
        d = _get_json("https://fr.wikipedia.org/w/api.php?" + q)
    except Exception:
        if _portail_active():
            suggestions = _repli_portail(terme, limite)
            try:
                import cache_recherche
                cache_recherche.set_articles(terme, limite, suggestions)
            except Exception:
                pass
            return suggestions
        raise
    suggestions = []
    for it in (d.get("query", {}).get("search") or []):
        titre = (it.get("title") or "").strip()
        if not titre:
            continue
        # le snippet contient du HTML (<span class="searchmatch">…)
        extrait = html.unescape(re.sub(r"<[^>]+>", "", it.get("snippet") or ""))
        extrait = " ".join(extrait.split())
        if est_lien_psychologie(titre, extrait):
            suggestions.append((titre, extrait))
    if not suggestions:
        suggestions = _repli_portail(terme, limite)
    suggestions = suggestions[:limite]
    try:
        import cache_recherche
        cache_recherche.set_articles(terme, limite, suggestions)
    except Exception:
        pass
    return suggestions
