# -*- coding: utf-8 -*-
"""
Complétion Wikipédia des cases vides/trop vagues d'une fiche.

Module partagé par l'interface Tk et l'interface Flet : une seule
logique (mêmes règles de sélection des cibles, mêmes protections
anti-429 de Wikipédia, même injection dans le glossaire).

Usage :
    completes, introuvables = completer(data, progression)
    # data est modifié en place (lignes des tableaux en place)

La complétion est CIRCULAIRE : pour chaque case à remplir, l'application
chercher d'abord la définition confirmée dans l'Encyclo (glossaire appris
des fiches précédentes) ; Wikipédia n'est interrogé qu'en complément.
avec_sources=True retourne aussi la répartition Encyclo/Wikipédia.
"""
import re
import time


def definition_encyclo(terme, glossaire=None):
    """Définition apprise pour un terme, si elle est exploitable.

    `glossaire` : dict de memoire (clés = termes en minuscules). Si non
    fourni, la mémoire est rechargée. Retourne None si inconnu ou vague.
    """
    if glossaire is None:
        try:
            import memoire
            glossaire = memoire.charger().get("glossaire", {})
        except Exception:
            return None
    from apprentissage import trouver_entree
    entree = trouver_entree(glossaire, terme)
    if not entree:
        return None
    d = (entree.get("definition") or "").strip()
    if len(d) < 30 or case_a_completer(d):
        return None
    return d


def case_a_completer(cellule) -> bool:
    """Case vide, trop courte ou visiblement tronquée."""
    c = (cellule or "").strip()
    if len(c) < 30:
        return True
    # phrase coupée : se termine par une préposition/conjonction
    return bool(re.search(r"\S+\s+(?:à|aux|a|de|du|des|la|le|les|"
                          r"l'|d'|en|sur|pour|par|et|chez|dans|ou)$",
                          c.lower()))


def _phrase(extrait, limite=220) -> str:
    """1-2 premières phrases, propre et tronquée net."""
    t = " ".join((extrait or "").split())
    if t.startswith("Pour les articles homonymes"):
        return ""
    if not t:
        return ""
    parties = re.split(r"(?<=\.)\s+", t)
    out = ""
    for p in parties:
        if len(out) + len(p) + 1 > limite and out:
            break
        out = (out + " " + p).strip()
    return out


def completer(data: dict, progression=None, avec_sources=False,
              densite_min=None):
    """Remplit les cases vides des tableaux de la fiche.

    D'abord l'Encyclo (définition apprise), ensuite Wikipédia.
    Retourne (nombre_complétées, liste_des_introuvables), ou avec
    avec_sources=True un triplet aussi avec {"encyclo": n, "wikipedia": n,
    "reseau": n}.
    data est modifié en place ; les définitions complétées sont aussi
    injectées dans le glossaire (mémoire).

    `densite_min` : si fourni, s'arrête quand la fiche atteint cette
    densité en caractères (utilisé pour viser ~1,5 feuille).
    """
    import wikipedia_suggestions as ws

    try:
        import memoire
        glossaire = memoire.charger().get("glossaire", {})
    except Exception:
        glossaire = {}

    cibles = []          # (section, index_ligne, index_colonne, terme)
    for face in ("recto", "verso"):
        for s in data.get(face, []):
            if s.get("type") != "table":
                continue
            if s.get("titre") == "Schéma — étapes":
                continue          # placeholder du modèle, pas un cours
            for i, ligne in enumerate(s.get("lignes", [])):
                if not ligne:
                    continue
                terme = (ligne[0] or "").strip()
                if not terme:
                    continue
                for j in range(1, len(ligne)):
                    if case_a_completer(ligne[j]):
                        cibles.append((s, i, j, terme))
    total, completes, introuvables = len(cibles), 0, []
    sources = {"encyclo": 0, "wikipedia": 0, "reseau": 0}

    def interroger(recherche):
        """Résumé Wikipédia avec retries anti-429 (module partagé)."""
        return ws.resume(recherche)

    ue = data.get("ue", "Général")
    for k, (s, i, j, terme) in enumerate(cibles, 1):
        if densite_min is not None:
            try:
                import memoire
                if memoire.densite_fiche(data) >= densite_min:
                    break
            except Exception:
                pass
        if progression:
            progression(f"Complétion {k}/{total} : {terme}…")
        # dates « William James (1842-1910) » et majuscule initiale
        recherche = re.sub(r"\s*\(\s*\d{4}\s*(?:-\s*\d{4})?\s*\)\s*$",
                           " ", terme).strip()
        if recherche and not recherche[0].isupper():
            recherche = recherche[0].upper() + recherche[1:]

        # 1. l'Encyclo d'abord : une définition déjà apprise et confirmée
        texte = definition_encyclo(recherche, glossaire)
        if texte:
            s["lignes"][i][j] = texte
            completes += 1
            sources["encyclo"] += 1
            continue

        # 2. Wikipédia en complément
        try:
            _titre, extrait = interroger(recherche)
            texte = _phrase(extrait)
            # page d'homonymie : ne pas remplir avec du contenu hors sujet
            debut = texte[:90].lower()
            if ("nom de famille" in debut or "peut désigner" in debut
                    or "homonymie" in debut
                    or "notamment porté par" in debut):
                raise ValueError("homonymie")
            if not texte:
                raise ValueError("résumé vide")
        except Exception as exc:
            if ws.est_erreur_reseau(exc):
                sources["reseau"] += 1
            else:
                introuvables.append(terme)
            time.sleep(1.0)          # évite le 429 de Wikipédia
            continue
        s["lignes"][i][j] = texte
        completes += 1
        sources["wikipedia"] += 1
        # apprentissage : la définition enrichit aussi le glossaire
        try:
            import memoire
            memoire.injecter_ressource(ue, "definition", terme, texte)
        except Exception:
            pass
        time.sleep(1.2)              # évite le 429 de Wikipédia
    if avec_sources:
        return completes, introuvables, sources
    return completes, introuvables
