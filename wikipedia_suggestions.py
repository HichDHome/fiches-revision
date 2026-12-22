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
import re
import time
import urllib.error
import urllib.parse
import urllib.request

_UA = {"User-Agent": "Fiches-RevisionPanel/1.0 (glossaire local, usage personnel)"}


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


def resume(titre):
    """Retourne (titre_canonique, extrait) ou lève une exception."""
    slug = urllib.parse.quote(titre.strip().replace(" ", "_"))
    d = _get_json("https://fr.wikipedia.org/api/rest_v1/page/summary/"
                  + slug + "?redirect=true")
    return (d.get("title") or titre, (d.get("extract") or "").strip())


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


def rechercher_articles(terme, limite=5):
    """Articles Wikipédia les plus pertinents pour un terme introuvable.

    Retourne [(titre, extrait_court)] ; la liste peut être vide.
    """
    q = urllib.parse.urlencode({
        "action": "query", "list": "search", "srsearch": terme,
        "format": "json", "srlimit": limite, "utf8": 1})
    d = _get_json("https://fr.wikipedia.org/w/api.php?" + q)
    suggestions = []
    for it in (d.get("query", {}).get("search") or []):
        titre = (it.get("title") or "").strip()
        if not titre:
            continue
        # le snippet contient du HTML (<span class="searchmatch">…)
        extrait = html.unescape(re.sub(r"<[^>]+>", "", it.get("snippet") or ""))
        suggestions.append((titre, " ".join(extrait.split())))
    return suggestions
