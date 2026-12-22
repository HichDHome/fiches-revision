# -*- coding: utf-8 -*-
"""
Extraction des documents de cours → sections de fiche.

Deux niveaux :
  1. si le document contient une **nomenclature numérotée** de sections
     (« 1. CONCEPTS ET NOTIONS CLÉS   les idées centrales… »), on la
     reproduit : titre, sous-titre, type de section et numérotation
     continue sur recto/verso ;
  2. sinon, on retombe sur l'analyse générique (notions, définitions,
     théories, auteurs, courants).

Dans les deux cas, les **termes seuls** (sans définition dans le document)
sont ajoutés à la fiche avec une définition vide, pour être complétés
ensuite par l'Encyclo ou Wikipédia. Si la fiche obtenue est trop courte
(< 1,5 feuille), on la complète automatiquement avec Wikipédia jusqu'à la
densité cible, sans dépasser environ 4 feuilles.
"""
import os
import re
import unicodedata

try:
    import parametres
except Exception:
    parametres = None

AUTO_TITRES = {"Concepts et notions clés", "Notions et concepts clés",
               "Définitions", "Théories, lois et modèles",
               "Auteurs et courants", "Auteurs", "Courants"}

# Densité approximative en caractères (A4 paysage, police du modèle) :
# ~1,5 feuille minimum, ~4 feuilles maximum.
MIN_DENSITE = 3500
MAX_DENSITE = 12000

RE_SECTION_NUM = re.compile(r"^\s*(?P<num>\d{1,2})\.\s+(?P<reste>.+)$")
RE_ATTENTION = re.compile(
    r"^\s*(?:[▲⚠]\s*)?ATTENTION(?:\s+PARTICULI[ÈE]RE)?\s*$",
    re.IGNORECASE)
RE_PUCE = re.compile(r"^\s*[▸•*\-]\s+")
RE_URL = re.compile(r"https?://|www\.", re.IGNORECASE)


def extraire_texte(chemins, progression=None) -> str:
    """Texte brut d'un ou plusieurs documents (PDF/Word/OneNote/texte)."""
    import lire_documents
    return lire_documents.extraire_plusieurs(chemins, progression)


def _auteurs_et_defaut():
    """(auteurs appris, liste par défaut) selon la discipline choisie."""
    auteurs_connus = []
    discipline = ""
    try:
        discipline = parametres.charger().get("discipline") or ""
        import memoire
        m = memoire.charger()
        auteurs_connus = [e["nom"] for e in m.get("auteurs", {}).values()]
    except Exception:
        pass
    if "psycho" in (discipline + " " + " ".join(auteurs_connus)).lower():
        defaut = None                      # liste intégrée
    else:
        defaut = []                        # générique
    return auteurs_connus, defaut


def _sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))


def _titre_lisible(t):
    """« CONCEPTS ET NOTIONS CLÉS » → « Concepts et notions clés »."""
    if not t.isupper():
        return t
    t2 = t.lower()
    t2 = t2[0].upper() + t2[1:]
    for acr in ("HAS", "CM", "UE", "ABA", "OMS", "TCC", "NFC", "IRM"):
        t2 = re.sub(r"\b" + acr + r"\b", acr, t2, flags=re.IGNORECASE)
    return t2


def _decouper_titre(reste):
    """Sépare « TITRE   sous-titre » (2+ espaces) ou « TITRE — sous-titre »."""
    parties = re.split(r"\s{2,}", reste, maxsplit=1)
    if len(parties) == 2:
        return parties[0].strip(), parties[1].strip()
    if " — " in reste:
        a, b = reste.split(" — ", 1)
        if a.isupper():
            return a.strip(), b.strip()
    return reste.strip(), ""


def _detecter_sections_numerotees(texte):
    """Repère les titres « N. TITRE   sous-titre » en majuscules."""
    sections, courante = [], None
    for ligne in texte.splitlines():
        m = RE_SECTION_NUM.match(ligne)
        if m:
            titre, sous = _decouper_titre(m.group("reste").strip())
            if titre and titre.isupper() and len(titre) <= 90:
                if courante is not None:
                    sections.append(courante)
                courante = {"numero": int(m.group("num")), "titre": titre,
                            "sous_titre": sous, "lignes": []}
                continue
        if RE_ATTENTION.match(ligne) and ligne.strip().isupper():
            if courante is not None:
                sections.append(courante)
            titre_attention = ligne.strip().lstrip("▲⚠").strip()
            courante = {"numero": None, "titre": titre_attention,
                        "sous_titre": "", "lignes": []}
            continue
        if courante is not None:
            courante["lignes"].append(ligne)
    if courante is not None:
        sections.append(courante)
    return sections


def _nettoyer_ligne(ligne):
    t = RE_PUCE.sub("", ligne.strip())
    t = re.sub(r"^(?:[⚠▲]\s*)+", "", t).strip()
    return t


def _items_de_liste(lignes):
    items = []
    for ligne in lignes:
        t = _nettoyer_ligne(ligne)
        if not t or RE_URL.search(t):
            continue
        if " : " in t:
            terme, detail = t.split(" : ", 1)
            items.append({"terme": terme.strip(), "detail": detail.strip()})
        else:
            items.append({"terme": t, "detail": ""})
    return items


def _lignes_table(lignes):
    """Lignes « Terme : définition », « Terme | définition » ou termes seuls."""
    entetes = {"terme définition", "terme définition / repère",
               "donnée élément", "danger conséquences", "élément contenu",
               "auteur apport", "auteur courant & apport",
               "théorie objet", "courant définition / figures"}
    entetes_norm = {
        re.sub(r"\s+", " ", re.sub(
            r"[^a-zA-ZÀ-ÿ0-9]+", " ", _sans_accents(e).lower())).strip()
        for e in entetes}
    lignes_out = []
    for ligne in lignes:
        t = _nettoyer_ligne(ligne)
        if not t or RE_URL.search(t):
            continue
        # Les tableaux Word sont souvent extraits avec des cellules séparées
        # par « | » : « Terme | Définition / repère ».
        if "|" in t:
            cellules = [c.strip() for c in t.split("|") if c.strip()]
            if len(cellules) >= 2:
                norm = [_sans_accents(c).lower() for c in cellules]
                entete = norm[0] in {
                    "terme", "donnee", "danger", "element", "auteur",
                    "theorie", "courant"} and any(
                    mot in norm[1] for mot in (
                        "definition", "element", "consequence", "contenu",
                        "apport", "objet", "figure", "repere"))
                if not entete:
                    lignes_out.append([cellules[0],
                                       " — ".join(cellules[1:])])
                continue
        norm = _sans_accents(re.sub(r"[^a-zA-ZÀ-ÿ0-9]+", " ", t).lower())
        norm = re.sub(r"\s+", " ", norm).strip()
        if norm in entetes_norm:
            continue
        if " : " in t:
            terme, detail = t.split(" : ", 1)
            lignes_out.append([terme.strip(), detail.strip()])
        elif " — " in t and len(t.split(" — ", 1)[0]) <= 60:
            terme, detail = t.split(" — ", 1)
            lignes_out.append([terme.strip(), detail.strip()])
        elif " - " in t and len(t.split(" - ", 1)[0]) <= 60:
            terme, detail = t.split(" - ", 1)
            lignes_out.append([terme.strip(), detail.strip()])
        else:
            lignes_out.append([t, ""])
    return lignes_out


def _section_depuis_detectee(sec, cases):
    """Convertit une section numérotée détectée en section de fiche.

    Retourne (categorie, section) ou (None, None) si la catégorie est
    désélectionnée dans les cases d'extraction.
    """
    titre_up = _sans_accents(sec["titre"].upper())
    titre = _titre_lisible(sec["titre"])
    sous = sec.get("sous_titre") or ""
    lignes = [l for l in sec["lignes"] if l.strip()]
    numero = sec.get("numero")

    def fabrique(type_, **kw):
        s = {"type": type_, "titre": titre, "auto": True}
        if sous:
            s["sous_titre"] = sous
        s.update(kw)
        if numero is not None:
            s["_numero_detecte"] = numero
        return s

    if "NOTION" in titre_up or "CONCEPT" in titre_up:
        if not cases.get("notions"):
            return None, None
        return "notions", fabrique("liste", items=_items_de_liste(lignes))
    if "DEFINITION" in titre_up:
        if not cases.get("definitions"):
            return None, None
        return "definitions", fabrique(
            "table", colonnes=["Terme", "Définition"],
            lignes=_lignes_table(lignes))
    if "THEORIE" in titre_up or "LOI" in titre_up or "MODELE" in titre_up:
        if not cases.get("theories"):
            return None, None
        return "theories", fabrique(
            "table", colonnes=["Théorie / Modèle", "Objet"],
            lignes=_lignes_table(lignes))
    if "AUTEUR" in titre_up or "COURANT" in titre_up:
        if not (cases.get("auteurs") or cases.get("courants")):
            return None, None
        return "auteurs", fabrique(
            "table", colonnes=["Auteur / Courant", "Apport"],
            lignes=_lignes_table(lignes))
    if "SCHEMA" in titre_up:
        return "schema", fabrique(
            "texte", paragraphes=[l.strip() for l in lignes if l.strip()])
    if "ATTENTION" in titre_up:
        return "attention", fabrique(
            "attention",
            texte=" ".join(l.strip() for l in lignes if l.strip()))
    if "PRECAUTION" in titre_up or "PIEGE" in titre_up:
        return "precautions", fabrique("liste", items=_items_de_liste(lignes))
    # Les sections sans rubrique reconnue sont des listes si leur contenu
    # est sous forme de puces (ex. « Opinion publique »), sinon des tableaux.
    if any(RE_PUCE.match(l) for l in lignes) and not any("|" in l for l in lignes):
        return "autre", fabrique("liste", items=_items_de_liste(lignes))
    return "autre", fabrique(
        "table", colonnes=["Élément", "Contenu"],
        lignes=_lignes_table(lignes))


def _sections_generiques(res, cases):
    """Sections de repli à partir de l'analyse générique."""
    sections = []
    termes = res.get("termes", [])
    if cases.get("notions") and (res["notions"] or termes):
        items = [{"terme": n, "detail": ""} for n in res["notions"]]
        vus = {_sans_accents(n.lower()) for n in res["notions"]}
        items += [{"terme": t, "detail": ""}
                  for t in termes if _sans_accents(t.lower()) not in vus]
        if items:
            sections.append(("notions", {
                "type": "liste", "titre": "Concepts et notions clés",
                "items": items, "auto": True}))
    if cases.get("definitions") and (res["definitions"] or termes):
        lignes = [[t, d] for t, d in res["definitions"]]
        vus = {_sans_accents(t.lower()) for t, _d in res["definitions"]}
        lignes += [[t, ""] for t in termes
                   if _sans_accents(t.lower()) not in vus]
        if lignes:
            sections.append(("definitions", {
                "type": "table", "titre": "Définitions",
                "colonnes": ["Terme", "Définition"],
                "lignes": lignes, "auto": True}))
    if cases.get("theories") and res["theories"]:
        sections.append(("theories", {
            "type": "table", "titre": "Théories, lois et modèles",
            "colonnes": ["Théorie / Modèle", "Objet"],
            "lignes": [[t, ""] for t in res["theories"]], "auto": True}))
    if (cases.get("auteurs") or cases.get("courants")) \
            and (res["auteurs"] or res["courants"]):
        lignes = [[a, ""] for a in res["auteurs"]] \
            + [[c, ""] for c in res["courants"]]
        sections.append(("auteurs", {
            "type": "table", "titre": "Auteurs et courants",
            "colonnes": ["Auteur / Courant", "Apport"],
            "lignes": lignes, "auto": True}))
    return sections


def analyser_en_sections(texte: str, nom_fichier: str,
                         cases: dict, progression=None) -> dict:
    """Analyse le texte et construit les sections cochées.

    `cases` : {notions, definitions, theories, auteurs, courants} → bool.
    Retourne {recto, verso, en_tete, journal, total}.
    """
    import analyser_cours
    texte = "\n".join(l for l in texte.splitlines()
                      if not l.strip().startswith("====="))
    auteurs_connus, defaut = _auteurs_et_defaut()
    from apprentissage import profil as construire_profil
    profil = construire_profil()
    res = analyser_cours.analyser(texte, auteurs_connus, defaut, profil=profil)
    try:
        en_tete = analyser_cours.detecter_en_tete(
            texte, nom_fichier,
            parametres.ues() if parametres else ())
    except Exception:
        en_tete = {}

    detectees = _detecter_sections_numerotees(texte)
    sections = []
    if detectees:
        presentes = set()
        for sec in detectees:
            categorie, construite = _section_depuis_detectee(sec, cases)
            if construite is not None:
                sections.append(construite)
                presentes.add(categorie)
        # catégories absentes de la nomenclature : repli générique
        for categorie, construite in _sections_generiques(res, cases):
            if categorie not in presentes:
                sections.append(construite)
    else:
        sections = [s for _c, s in _sections_generiques(res, cases)]

    # Les sections issues de la nomenclature passent aussi par les règles de
    # pertinence ; les paragraphes et blocs d'attention restent intacts.
    exclusions_sections = []
    if detectees:
        import psychologie
        filtrees = []
        for sec in sections:
            sec, exclusions = psychologie.filtrer_section(sec, profil)
            filtrees.append(sec)
            exclusions_sections.extend(exclusions)
        sections = filtrees
    res["exclusions_section"] = exclusions_sections

    # numérotation continue sur recto/verso, puis répartition en deux colonnes
    for i, s in enumerate(sections, 1):
        s.pop("_numero_detecte", None)
        s["numero"] = i
    moitie = (len(sections) + 1) // 2
    recto, verso = sections[:moitie], sections[moitie:]
    for s in recto:
        s["face"] = "recto"
    for s in verso:
        s["face"] = "verso"

    journal = (f"Extraction : {len(res['definitions'])} définitions, "
               f"{len(res['notions'])} notions, {len(res['theories'])} "
               f"théories, {len(res['auteurs'])} auteurs, "
               f"{len(res['courants'])} courants"
               + (f" — {len(detectees)} sections numérotées reconnues"
                  if detectees else "")
               + " — éditez puis générez.")
    exclusions_uniques = []
    vues = set()
    for decision in (res.get("exclusions", []) + exclusions_sections):
        cle = (_sans_accents((decision.get("terme") or "").lower()),
               decision.get("categorie"))
        if cle not in vues:
            vues.add(cle)
            exclusions_uniques.append(decision)
    exclusions_total = len(exclusions_uniques)
    if exclusions_total:
        noms = list(dict.fromkeys(
            d.get("terme", "") for d in exclusions_uniques if d.get("terme")))
        journal += (f" {exclusions_total} entrée(s) écartée(s) comme artefact "
                    "ou hors psychologie ; les termes ambigus sont conservés.")
        if noms:
            journal += " Exclus : " + ", ".join(noms[:5])
            if len(noms) > 5:
                journal += "…"

    # enrichissement Wikipédia si la fiche est trop courte
    pseudo = {"recto": recto, "verso": verso,
              "ue": en_tete.get("ue") or "Général"}
    try:
        import memoire
        densite = memoire.densite_fiche(pseudo)
    except Exception:
        densite = 0
    if densite < MIN_DENSITE and (recto or verso):
        from completion_wikipedia import completer
        if progression:
            progression(f"Fiche courte ({densite} caractères) : "
                        "enrichissement Wikipédia…")
        try:
            completes, _introuvables, _sources = completer(
                pseudo, progression, avec_sources=True,
                densite_min=MIN_DENSITE)
            recto, verso = pseudo["recto"], pseudo["verso"]
            journal += (f" Enrichissement Wikipédia : {completes} "
                        "définition(s) ajoutée(s).")
        except Exception as ex:
            journal += f" Enrichissement Wikipédia impossible : {ex}."
    elif densite > MAX_DENSITE:
        journal += (f" Densité {densite} caractères : la fiche dépasse "
                    "environ 4 feuilles — supprime les entrées non "
                    "pertinentes.")

    res["exclusions_uniques"] = exclusions_uniques
    total = sum(len(s.get("lignes", [])) + len(s.get("items", []))
                + len(s.get("paragraphes", []))
                for s in recto + verso)
    return {"recto": recto, "verso": verso, "en_tete": en_tete,
            "journal": journal, "total": total,
            "decisions": res.get("decisions", []),
            "exclusions": res.get("exclusions", []),
            "exclusions_section": exclusions_sections,
            "exclusions_uniques": exclusions_uniques}


def _est_section_automatique(sec):
    """Reconnaît aussi les catégories générées par les anciennes versions.

    Les fiches enregistrées avant l'ajout du drapeau `auto` ne portent pas
    cette marque. On reconnaît leurs titres génériques (éventuellement
    suivis d'une précision entre parenthèses), sans effacer une catégorie
    personnalisée comme « Mon résumé ».
    """
    if sec.get("auto"):
        return True
    titre = _sans_accents((sec.get("titre") or "").strip().lower())
    titre = re.sub(r"\s*\([^)]*\)", "", titre).strip()
    titres_auto = {_sans_accents(t.lower()) for t in AUTO_TITRES}
    return titre in titres_auto


def remplir_fiche(data: dict, sections: dict, champs: dict) -> list[str]:
    """Injecte les sections analysées dans la fiche (les sections générées
    et les anciennes catégories automatiques sont remplacées, les
    catégories manuelles conservées).

    `champs` : valeurs actuelles {titre, sous_titre, numero, ue}.
    Retourne la liste des découvertes (en-tête auto) pour le journal.
    """
    decouverts = []
    for face in ("recto", "verso"):
        data[face] = [s for s in data.get(face, [])
                      if not _est_section_automatique(s)]
    data["recto"] = sections["recto"] + data.get("recto", [])
    data["verso"] = sections["verso"] + data.get("verso", [])

    en = sections.get("en_tete") or {}
    if en.get("numero") and not (champs.get("numero") or "").strip():
        decouverts.append(f"CM n°{en['numero']}")
    if en.get("ue") and (champs.get("ue") or "").strip() in ("", "Général"):
        decouverts.append(f"UE « {en['ue']} »")
    if en.get("titre") and not (champs.get("titre") or "").strip():
        decouverts.append("titre")
    if en.get("sous_titre") and not (champs.get("sous_titre") or "").strip():
        decouverts.append("sous-titre")
    if not (champs.get("titre") or "").strip() and "titre" not in decouverts \
            and nom_fichier_titre(champs):
        decouverts.append("titre (nom du document)")
    return decouverts


def nom_fichier_titre(champs: dict) -> str | None:
    p = champs.get("premier_document") or ""
    return os.path.splitext(os.path.basename(p))[0] if p else None
