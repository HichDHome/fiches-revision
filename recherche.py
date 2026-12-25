# -*- coding: utf-8 -*-
"""
recherche.py : moteur de recherche dans des bases ouvertes, au service
des fiches de révision (toutes disciplines).

Sources actuelles (voir sources.json — ajoute les tiennes librement) :
    wikipedia_fr/en : encyclopédie libre (définitions, repères)
    wikidata        : base de connaissances structurée
    openalex        : 250M+ travaux scientifiques indexés
    pubmed          : 35M+ références biomédicales (résumés inclus)
    hal             : archive ouverte française (thèses, articles)

Usage :
    python recherche.py "dopamine"                  # toutes les sources actives
    python recherche.py "effet Stroop" -s wikipedia_fr,pubmed
    python recherche.py "Trouble déficitaire de l'attention" --json resultat.json
    python recherche.py --lister                    # sources disponibles
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# Résolu relativement à ce fichier, pas au dossier de lancement : l'app peut
# être lancée depuis n'importe quel répertoire (raccourci, .bat, autre CWD).
FICHIER_SOURCES = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "sources.json")
UA = "Fiches-Revision/0.1 (fiches de revision - usage personnel)"


# ----------------------------------------------------------------------------
# Registre
# ----------------------------------------------------------------------------
def charger_sources():
    with open(FICHIER_SOURCES, encoding="utf-8") as f:
        return json.load(f)


def _get(url, timeout=15):
    """GET JSON avec retries anti-429 (rate-limit des sources ouvertes).

    En cas de réponse 429, attend avec un backoff exponentiel et réessaie
    jusqu'à 3 fois avant de propager l'erreur à l'appelant.
    """
    pause = 4.0
    for essai in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as e:
            if e.code != 429 or essai == 2:
                raise
            time.sleep(pause)
            pause *= 2
    raise RuntimeError("Source inaccessible (rate-limit persistant)")


# ----------------------------------------------------------------------------
# Connecteurs (une fonction par type de source)
# ----------------------------------------------------------------------------
def src_wikipedia(req, cfg):
    """Recherche + extrait texte de l'intro des articles."""
    if os.environ.get("FICHES_PORTAIL", "").lower() in {
            "1", "true", "oui", "yes"}:
        try:
            from wikipedia_portail import rechercher_dans_portail
            items = rechercher_dans_portail(req, limite=cfg.get("limite", 3))
            if items:
                return [{"titre": it["titre"], "texte": it["texte"],
                         "url": it.get("url", "")} for it in items]
        except Exception:
            pass       # repli sur la recherche Wikipédia classique ci-dessous
    api = f"https://{cfg.get('lang', 'fr')}.wikipedia.org/w/api.php"
    d = _get(f"{api}?action=query&list=search&srsearch="
             f"{urllib.parse.quote(req)}&format=json&srlimit={cfg.get('limite', 3)}")
    titres = [h["title"] for h in d.get("query", {}).get("search", [])]
    if not titres:
        return []
    d2 = _get(f"{api}?action=query&prop=extracts&explaintext=1&exintro=1&format=json"
              f"&titles={urllib.parse.quote('|'.join(titres))}&redirects=1")
    pages = d2.get("query", {}).get("pages", {})
    out = []
    for pid, p in pages.items():
        extrait = (p.get("extract") or "").strip()
        if extrait:
            out.append({"titre": p.get("title", ""),
                        "texte": extrait[:800],
                        "url": f"https://{cfg.get('lang', 'fr')}.wikipedia.org/wiki/"
                               f"{urllib.parse.quote(p.get('title', '').replace(' ', '_'))}"})
    # Prédiction disciplinaire strictement psychologie (Wikipedia FR) :
    # chaque résultat est étiqueté avec sa branche issue de l'arborescence
    # du Portail:Psychologie, puis trié psychologie d'abord.
    if cfg.get("lang", "fr") == "fr" and out:
        try:
            import psychologie_arborescence as pa
            out = pa.predire(out)
        except Exception:
            pass       # la prédiction est un appoint, jamais un bloqueur
    return out


def src_wikidata(req, cfg):
    """Recherche d'entités et récupération de leur description."""
    lang = cfg.get("lang", "fr")
    d = _get(f"https://www.wikidata.org/w/api.php?action=wbsearchentities"
             f"&search={urllib.parse.quote(req)}&language={lang}&format=json"
             f"&limit={cfg.get('limite', 3)}")
    out = []
    for e in d.get("search", []):
        out.append({"titre": e.get("label", ""),
                    "texte": f"{e.get('description', '')} "
                             f"[id: {e.get('id', '')}]",
                    "url": e.get("concepturi", "")})
    return out


def src_openalex(req, cfg):
    """Travaux scientifiques indexés (titre, année, venue)."""
    d = _get("https://api.openalex.org/works?search="
             f"{urllib.parse.quote(req)}&per-page={cfg.get('limite', 5)}"
             "&select=title,publication_year,doi,cited_by_count,primary_location")
    out = []
    for w in d.get("results", []):
        loc = (w.get("primary_location") or {}).get("source") or {}
        out.append({"titre": w.get("title", ""),
                    "texte": f"({w.get('publication_year', '?')}, "
                             f"cité {w.get('cited_by_count', 0)}x) — "
                             f"{loc.get('display_name', 'venue inconnue')}",
                    "url": w.get("doi") or ""})
    return out


def src_pubmed(req, cfg):
    """Références biomédicales avec résumés (E-utilities)."""
    n = cfg.get("limite", 5)
    d = _get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
             f"?db=pubmed&term={urllib.parse.quote(req)}&retmax={n}&retmode=json")
    ids = d.get("esearchresult", {}).get("idlist", [])
    if not ids:
        return []
    d2 = _get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
              f"?db=pubmed&id={','.join(ids)}&retmode=json")
    out = []
    for pid in ids:
        doc = d2.get("result", {}).get(pid, {})
        if not doc:
            continue
        out.append({"titre": doc.get("title", ""),
                    "texte": f"({doc.get('pubdate', '?')}) — "
                             f"{doc.get('fulljournalname', '')}",
                    "url": f"https://pubmed.ncbi.nlm.nih.gov/{pid}/"})
    return out


def src_hal(req, cfg):
    """Archive ouverte française (HAL)."""
    d = _get("https://api.archives-ouvertes.fr/search/?q="
             f"{urllib.parse.quote(req)}&wt=json&rows={cfg.get('limite', 5)}"
             "&fl=title_s,producedDateY_i,uri_s,journalTitle_s")
    out = []
    for doc in d.get("response", {}).get("docs", []):
        titre = doc.get("title_s", [""])[0] if doc.get("title_s") else ""
        out.append({"titre": titre,
                    "texte": f"({doc.get('producedDateY_i', '?')}) — "
                             f"{doc.get('journalTitle_s', [''])[0] if doc.get('journalTitle_s') else 'HAL'}",
                    "url": doc.get("uri_s", "")})
    return out


CONNECTEURS = {
    "wikipedia": src_wikipedia,
    "wikidata": src_wikidata,
    "openalex": src_openalex,
    "pubmed": src_pubmed,
    "hal": src_hal,
}


# ----------------------------------------------------------------------------
# Orchestration
# ----------------------------------------------------------------------------
def chercher(requete, noms=None, utiliser_cache=True):
    """Interroge les sources actives (ou celles listées). Retourne {source: résultats}.

    Quand `noms` est une liste non vide, ce choix explicite prime sur le
    drapeau « actif » de sources.json ; sinon seules les sources actives
    sont interrogées (comportement historique).

    Les résultats sont mis en cache à l'illimité (`cache_recherche`) :
    une requête déjà connue n'entraîne pas de nouvel appel réseau, sauf
    `utiliser_cache=False` (rafraîchissement forcé).
    """
    if utiliser_cache:
        try:
            import cache_recherche
            en_cache = cache_recherche.get_recherche(requete, noms)
            if en_cache is not None:
                return en_cache
        except Exception:
            pass       # le cache est un appoint, jamais un bloqueur
    reg = charger_sources()
    res = {}
    for nom, cfg in reg["sources"].items():
        if noms:
            if nom not in noms:
                continue
        elif not cfg.get("actif", True):
            continue
        fn = CONNECTEURS.get(cfg["type"])
        if fn is None:
            print(f"  [!] type de source inconnu : {cfg['type']} ({nom})",
                  file=sys.stderr)
            continue
        try:
            res[nom] = fn(requete, cfg)
        except Exception as e:
            res[nom] = []
            print(f"  [!] {nom} indisponible : {e}", file=sys.stderr)
    if utiliser_cache:
        try:
            import cache_recherche
            cache_recherche.set_recherche(requete, noms, res)
        except Exception:
            pass       # le résultat reste utilisable si le cache est inaccessible
    return res


def chercher_sans_cache(requete, noms=None):
    """Force un rafraîchissement : invalide l'entrée puis la renouvelle.

    L'entrée est invalidée d'abord, donc `chercher` la recharge auprès des
    sources et met le nouveau résultat en cache.
    """
    try:
        import cache_recherche
        cache_recherche.invalider(requete, noms)
    except Exception:
        pass
    return chercher(requete, noms, utiliser_cache=True)


def resume(requete, noms=None, longueur=600):
    """Retourne un résumé texte du premier résultat trouvé (pour l'éditeur)."""
    res = chercher(requete, noms)
    for source, items in res.items():
        for it in items:
            txt = (it.get("texte") or "").strip()
            if txt:
                return f"[{source}] {it['titre']}\n\n{txt[:longueur]}"
    return ""


def afficher(requete, res):
    print(f"\n=== FICHES-RÉVISION : « {requete} » ===\n")
    for source, items in res.items():
        desc = charger_sources()["sources"][source].get("description", "")
        print(f"--- {source} — {desc}")
        if not items:
            print("    (aucun résultat)")
        for it in items:
            print(f"  • {it['titre']}")
            print(f"      {it['texte']}")
            if it.get("url"):
                print(f"      {it['url']}")
        print()


def main():
    ap = argparse.ArgumentParser(description="Fiches-Revision - moteur de sources ouvertes")
    ap.add_argument("requete", nargs="?", help="Terme ou concept à rechercher")
    ap.add_argument("-s", "--sources", default=None,
                    help="Sources à interroger, séparées par des virgules")
    ap.add_argument("--json", default=None, help="Sauvegarder les résultats en JSON")
    ap.add_argument("--lister", action="store_true",
                    help="Lister les sources du registre")
    ap.add_argument("--rafraichir", action="store_true",
                    help="Ignorer le cache et renouveler les résultats")
    ap.add_argument("--cache", choices=["stats", "vider"], default=None,
                    help="Stats du cache ou vidage complet du cache")
    args = ap.parse_args()

    if args.cache:
        import cache_recherche
        if args.cache == "stats":
            s = cache_recherche.stats()
            print(f"Cache : {s['recherches']} recherche(s), "
                  f"{s['resumes']} résumé(s), {s['articles']} suggestion(s).")
        else:
            cache_recherche.vider()
            print("Cache vidé.")
        return

    if args.lister:
        reg = charger_sources()
        for nom, cfg in reg["sources"].items():
            etat = "actif" if cfg.get("actif", True) else "INACTIF"
            print(f"{nom:15s} [{cfg['type']:9s}] {etat:7s} — {cfg.get('description', '')}")
        return

    if not args.requete:
        ap.error("donne une requête, ou utilise --lister")
    noms = set(args.sources.split(",")) if args.sources else None
    if args.rafraichir:
        res = chercher_sans_cache(args.requete, noms)
    else:
        res = chercher(args.requete, noms)
    afficher(args.requete, res)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"requete": args.requete, "resultats": res}, f,
                      ensure_ascii=False, indent=2)
        print(f"OK : résultats -> {args.json}")


if __name__ == "__main__":
    main()
