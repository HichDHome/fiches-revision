# -*- coding: utf-8 -*-
"""Scanner Wikipédia des définitions et explications fournies.

Contrairement à « Compléter la fiche » (qui ne remplit que les cases
vides), le scanner parcourt TOUT le contenu fourni dans les fiches —
termes, définitions et explications des tableaux et des listes — et
interroge Wikipédia pour chaque terme afin de produire de la data
structurée dans la mémoire :

  - glossaire : nouvelles entrées (source Wikipédia ou fiche), variantes
    Wikipédia pour les termes déjà connus (même quand une définition
    existe déjà), UE déduite du texte scanné ;
  - auteurs   : notices créées ou enrichies depuis les fiches et Wikipédia.

Les fiches elles-mêmes ne sont pas modifiées. Module partagé, sans
dépendance à une interface graphique.

Usage :
    stats = scanner_fiches([(nom_fiche, data)], progression)
    print(message_stats(stats))
"""
import re
import time
from datetime import date


def _termes_et_auteurs(data):
    """Extrait (terme, explication) et (auteur, contribution) d'une fiche.

    Plus large que memoire.extraire_connaissances : tout tableau est lu
    (terme = première cellule, explication = autres cellules remplies),
    y compris les lignes sans définition, et les listes à détail.
    """
    termes, auteurs = [], []
    for cote in ("recto", "verso"):
        for s in data.get(cote, []):
            if s.get("type") == "table":
                if s.get("titre") == "Schéma — étapes":
                    continue          # placeholder du modèle, pas un cours
                cols = [c.lower() for c in s.get("colonnes", [])]
                est_auteurs = bool(cols) and "auteur" in cols[0]
                for ligne in s.get("lignes", []):
                    if not ligne or not (ligne[0] or "").strip():
                        continue
                    terme = ligne[0].strip()
                    if not _terme_valide(terme):
                        continue
                    morceaux = [c.strip() for c in ligne[1:]
                                if c and c.strip()]
                    explication = " — ".join(morceaux)
                    if est_auteurs:
                        auteurs.append((terme, explication))
                    else:
                        termes.append((terme, explication))
            elif s.get("type") == "liste":
                for it in s.get("items", []):
                    if not isinstance(it, dict):
                        continue
                    terme = (it.get("terme") or "").strip()
                    if not _terme_valide(terme):
                        continue
                    termes.append((terme, (it.get("detail") or "").strip()))
    return termes, auteurs


def _terme_valide(terme):
    """Filtre les faux termes : URLs, légendes, titres de sections."""
    if not terme or len(terme) > 60 or len(terme) < 2:
        return False
    bas = terme.lower()
    if "http" in bas or "://" in bas:
        return False
    if re.search(r"\.(jpg|jpeg|png|gif|bmp|pdf)$", bas):
        return False
    if bas.startswith(("adapté de", "source", "figure", "schéma")):
        return False
    # titres de sections en majuscules (« INTRODUCTION », « CONCLUSION »)
    if terme.isupper() and len(terme) >= 8:
        return False
    return True


def _explanation_exploitable(texte):
    """Une explication de fiche devient de la data si c'est une vraie
    définition : assez longue, pas une URL/légende, pas tronquée."""
    from completion_wikipedia import case_a_completer
    t = " ".join((texte or "").split())
    if len(t) < 40 or case_a_completer(t):
        return ""
    if "http" in t.lower() or re.search(
            r"\.(jpg|jpeg|png|gif|bmp|pdf)\b", t.lower()):
        return ""
    return t


def _recherche(terme):
    """Nettoie un terme pour la recherche Wikipédia (dates, majuscule)."""
    r = re.sub(r"\s*\(\s*\d{4}\s*(?:-\s*\d{4})?\s*\)\s*$", " ", terme)
    r = r.strip()
    if r and not r[0].isupper():
        r = r[0].upper() + r[1:]
    return r


def _resume_wiki(terme):
    """Résumé Wikipédia d'un terme via le module partagé (retries anti-429).

    Retourne (titre_canonique, phrase) ou lève une exception (terme
    introuvable, homonymie, Wikipédia injoignable…).
    """
    from completion_wikipedia import _phrase
    import wikipedia_suggestions as ws
    titre, extrait = ws.resume(_recherche(terme))
    phrase = _phrase(extrait, 300)
    debut = phrase[:90].lower()
    if ("nom de famille" in debut or "peut désigner" in debut
            or "homonymie" in debut or "notamment porté par" in debut):
        raise ValueError("homonymie")
    if not phrase:
        raise ValueError("résumé vide")
    return titre, phrase


def scanner_fiches(fiches, progression=None):
    """Scanne des fiches et produit de la data dans la mémoire.

    fiches : liste de (nom, data) — data est le dict d'une fiche.
    progression : callback optionnel recevant un message de progression.
    Retourne un dict de stats (voir message_stats).
    """
    import memoire
    import wikipedia_suggestions as ws

    m = memoire.charger()
    today = date.today().isoformat()

    # 1. Rassemble termes/explications et auteurs de toutes les fiches.
    termes = {}      # cle -> {terme, explications, ues, fiches}
    auteurs = {}     # cle -> {nom, contributions, ues}
    texte_total = []
    for nom, data in fiches:
        ue_fiche = (data.get("ue") or "").strip() or "Général"
        texte_total.append((data.get("titre") or "") + " "
                           + (data.get("sous_titre") or ""))
        ts, aus = _termes_et_auteurs(data)
        for terme, exp in ts:
            cle = terme.lower()
            t = termes.setdefault(cle, {"terme": terme, "explications": [],
                                        "ues": set(), "fiches": set()})
            if exp:
                t["explications"].append(exp)
                texte_total.append(exp)
            t["ues"].add(ue_fiche)
            t["fiches"].add(nom)
        for nom_a, contrib in aus:
            cle = nom_a.lower()
            a = auteurs.setdefault(cle, {"nom": nom_a,
                                         "contributions": [], "ues": set()})
            if contrib:
                a["contributions"].append(contrib)
                texte_total.append(contrib)
            a["ues"].add(ue_fiche)

    # UE globale : celle des fiches si unique, sinon déduite du texte.
    ues_fiches = {u for t in termes.values() for u in t["ues"]}
    ues_fiches |= {u for a in auteurs.values() for u in a["ues"]}
    ues_fiches.discard("Général")
    ue_globale = (ues_fiches.pop() if len(ues_fiches) == 1 else "Général")
    if ue_globale == "Général":
        import apprendre_wiki
        ue_globale, score = apprendre_wiki.detecter_ue(
            " ".join(texte_total), m)
        if score == 0:
            ue_globale = "Général"

    stats = {"fiches": len(fiches), "termes": len(termes), "nouveaux": 0,
             "enrichis": 0, "confirmes": 0, "wikipedia": 0, "fiche": 0,
             "introuvables": [], "auteurs": 0, "ue": ue_globale,
             "reseau": 0}

    def ue_de(ues, titre="", extrait=""):
        """UE d'un terme : celle de ses fiches, sinon déduite de Wikipédia."""
        candidates = {u for u in ues if u and u != "Général"}
        if candidates:
            return sorted(candidates)[0]
        if ue_globale != "Général":
            return ue_globale
        if titre or extrait:
            import apprendre_wiki
            ue, score = apprendre_wiki.detecter_ue(titre + "\n" + extrait, m)
            if score > 0:
                return ue
        return "Général"

    # 2. Scan des termes : Wikipédia pour chaque terme fourni.
    total = len(termes)
    for k, (cle, t) in enumerate(termes.items(), 1):
        if progression:
            progression(f"Scan {k}/{total} : {t['terme']}…")
        entree = m["glossaire"].get(cle)
        wiki = None
        try:
            wiki = _resume_wiki(t["terme"])
        except Exception as exc:
            if ws.est_erreur_reseau(exc):
                stats["reseau"] += 1
            else:
                stats["introuvables"].append(t["terme"])
            time.sleep(1.0)          # évite le 429 de Wikipédia
        if wiki:
            stats["wikipedia"] += 1
            titre, phrase = wiki
            ue = ue_de(t["ues"], titre, phrase)
            if entree is None:
                m["glossaire"][cle] = {
                    "terme": t["terme"], "definition": phrase,
                    "fiches": sorted(t["fiches"]),
                    "occurrences": len(t["fiches"]), "ue": ue,
                    "type": "definition", "source": "wikipedia",
                    "titre_wikipedia": titre, "maj": today,
                }
                stats["nouveaux"] += 1
            else:
                known = [entree.get("definition", "")] \
                    + list(entree.get("variantes", []))
                if phrase in known:
                    stats["confirmes"] += 1
                else:
                    # alternative Wikipédia proposée, même si une
                    # définition existe déjà
                    entree.setdefault("variantes", []).append(phrase)
                    entree["variantes"] = entree["variantes"][:5]
                    entree["source_wikipedia"] = titre
                    entree["maj"] = today
                    stats["enrichis"] += 1
                if len((entree.get("definition") or "").strip()) < 30:
                    # définition existante trop vague : Wikipédia prend le
                    # relais, l'ancienne définition devient une variante
                    ancien = (entree.get("definition") or "").strip()
                    if ancien:
                        entree.setdefault("variantes", []).insert(0, ancien)
                        entree["variantes"] = entree["variantes"][:5]
                    entree["definition"] = phrase
                    entree["maj"] = today
            time.sleep(1.2)          # évite le 429 de Wikipédia
        elif entree is None:
            # Wikipédia muet : les explications fournies produisent
            # quand même de la data (source « fiche »).
            exploitées = [e for e in
                          (_explanation_exploitable(x)
                           for x in t["explications"]) if e]
            if exploitées:
                m["glossaire"][cle] = {
                    "terme": t["terme"],
                    "definition": max(exploitées, key=len),
                    "fiches": sorted(t["fiches"]),
                    "occurrences": len(t["fiches"]),
                    "ue": ue_de(t["ues"]), "type": "definition",
                    "source": "fiche", "maj": today,
                }
                stats["nouveaux"] += 1
                stats["fiche"] += 1

    # 3. Scan des auteurs : notices créées/enrichies.
    for cle, a in auteurs.items():
        if progression:
            progression(f"Auteur : {a['nom']}…")
        entree = m["auteurs"].get(cle)
        contrib = max(a["contributions"], key=len) \
            if a["contributions"] else ""
        wiki = None
        try:
            wiki = _resume_wiki(a["nom"])
        except Exception:
            time.sleep(1.0)
        if entree is None:
            if not contrib and wiki:
                contrib = wiki[1]
            m["auteurs"][cle] = {
                "nom": a["nom"], "contribution": contrib,
                "ue": ue_de(a["ues"], *(wiki or ("", ""))),
                "source": "wikipedia" if (wiki and not a["contributions"]
                                          ) else "fiche",
                "maj": today,
            }
            stats["auteurs"] += 1
        else:
            if not (entree.get("contribution") or "").strip() and contrib:
                entree["contribution"] = contrib
            if (entree.get("ue") or "Général") == "Général":
                ue = ue_de(a["ues"])
                if ue != "Général":
                    entree["ue"] = ue
            entree["maj"] = today
            stats["auteurs"] += 1
        time.sleep(1.2)

    memoire.sauvegarder(m)
    return stats


def message_stats(s):
    """Résumé d'un scan, prêt à afficher dans l'interface."""
    parties = [f"{s['termes']} terme(s) scannés"]
    if s["wikipedia"]:
        parties.append(f"Wikipédia : {s['wikipedia']}")
    if s["nouveaux"]:
        parties.append(f"{s['nouveaux']} nouvelle(s) entrée(s)")
    if s["enrichis"]:
        parties.append(f"{s['enrichis']} enrichie(s)")
    if s["confirmes"]:
        parties.append(f"{s['confirmes']} confirmée(s)")
    if s["fiche"]:
        parties.append(f"{s['fiche']} créée(s) depuis la fiche")
    msg = "Scan : " + ", ".join(parties) + f" — UE : {s['ue']}."
    if s.get("reseau"):
        msg += (f" Wikipédia injoignable pour {s['reseau']} terme(s) : "
                "vérifie ta connexion Internet.")
    if s["auteurs"]:
        msg += f" {s['auteurs']} auteur(s)."
    if s["introuvables"]:
        msg += " Introuvables : " + ", ".join(s["introuvables"][:6]) \
            + ("…" if len(s["introuvables"]) > 6 else "") + "."
    return msg
