# -*- coding: utf-8 -*-
"""
Extraction des documents de cours → sections de fiche.

Même logique que l'interface Tk (lecture multi-formats, analyse,
en-tête auto), factorisée ici pour l'interface Flet.
"""
import os

try:
    import parametres
except Exception:
    parametres = None

AUTO_TITRES = {"Concepts et notions clés", "Notions et concepts clés",
               "Définitions", "Théories, lois et modèles",
               "Auteurs et courants"}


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
    # l'appli est générique : la liste d'auteurs intégrée (psychologie) ne
    # sert que si la discipline s'y prête ; sinon générique (pas de liste)
    if "psycho" in (discipline + " " + " ".join(auteurs_connus)).lower():
        defaut = None                      # liste intégrée
    else:
        defaut = []                        # générique
    return auteurs_connus, defaut


def analyser_en_sections(texte: str, nom_fichier: str,
                         cases: dict) -> dict:
    """Analyse le texte et construit les sections cochées.

    `cases` : {notions, definitions, theories, auteurs, courants} → bool.
    Retourne {recto, verso, en_tete, journal}.
    """
    import analyser_cours
    # les séparateurs « ===== fichier ===== » ajoutés par le regroupement
    # de plusieurs documents ne font pas partie du cours : on les retire
    # pour l'analyse et la détection de l'en-tête
    texte = "\n".join(l for l in texte.splitlines()
                      if not l.strip().startswith("====="))
    auteurs_connus, defaut = _auteurs_et_defaut()
    res = analyser_cours.analyser(texte, auteurs_connus, defaut)

    recto, verso = [], []
    if cases.get("notions") and res["notions"]:
        recto.append({"type": "liste", "titre": "Concepts et notions clés",
                      "items": [{"terme": n, "detail": ""}
                                for n in res["notions"]]})
    if cases.get("definitions") and res["definitions"]:
        recto.append({"type": "table", "titre": "Définitions",
                      "colonnes": ["Terme", "Définition"],
                      "lignes": [[t, d] for t, d in res["definitions"]]})
    if cases.get("theories") and res["theories"]:
        verso.append({"type": "table", "titre": "Théories, lois et modèles",
                      "colonnes": ["Théorie / Modèle", "Objet"],
                      "lignes": [[t, ""] for t in res["theories"]]})
    if (cases.get("auteurs") or cases.get("courants")) \
            and (res["auteurs"] or res["courants"]):
        lignes = [[a, ""] for a in res["auteurs"]] \
            + [[c, ""] for c in res["courants"]]
        verso.append({"type": "table", "titre": "Auteurs et courants",
                      "colonnes": ["Auteur / Courant", "Apport"],
                      "lignes": lignes})

    n = 1
    for s in recto:
        s["face"] = "recto"
        s["numero"] = n
        n += 1
    n = 1
    for s in verso:
        s["face"] = "verso"
        s["numero"] = n
        n += 1

    try:
        en_tete = analyser_cours.detecter_en_tete(
            texte, nom_fichier,
            parametres.ues() if parametres else ())
    except Exception:
        en_tete = {}

    total = sum(len(res[k]) for k in ("notions", "theories", "auteurs",
                                      "courants")) + len(res["definitions"])
    journal = (f"Extraction : {len(res['definitions'])} définitions, "
               f"{len(res['notions'])} notions, {len(res['theories'])} "
               f"théories, {len(res['auteurs'])} auteurs, "
               f"{len(res['courants'])} courants — éditez puis générez.")
    return {"recto": recto, "verso": verso, "en_tete": en_tete,
            "journal": journal, "total": total}


def remplir_fiche(data: dict, sections: dict, champs: dict) -> list[str]:
    """Injecte les sections analysées dans la fiche (les sections auto
    précédentes sont remplacées, les manuelles conservées).

    `champs` : valeurs actuelles {titre, sous_titre, numero, ue}.
    Retourne la liste des découvertes (en-tête auto) pour le journal.
    """
    decouverts = []
    for face in ("recto", "verso"):
        data[face] = [s for s in data.get(face, [])
                      if s.get("titre") not in AUTO_TITRES]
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
