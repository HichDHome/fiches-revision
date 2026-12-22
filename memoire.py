# -*- coding: utf-8 -*-
"""
Mémoire de Fiches-Revision : apprentissage persistant entre les fiches.

Chaque fiche générée enrichit `memoire_fiches.json` :
    - glossaire   : termes définis, cumulés et dédupliqués d'une fiche à l'autre
                    (une même définition retrouvée = fiabilité accrue)
    - auteurs     : auteurs cités dans les fiches
    - densites    : historique (nb de caractères -> police -> pages obtenues)
                    pour SUGGÉRER la bonne taille de police dès la prochaine fiche
    - journal     : historique des générations

Usage :
    python memoire.py --enregistrer ma_fiche.json --police 6.0
    python memoire.py --stats
    python memoire.py --glossaire            # tout le glossaire
    python memoire.py --glossaire "dopamine" # une entrée
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import date

# La base de données vit en dehors du dépôt git et de tout projet lié
# (skins...) : %LOCALAPPDATA%\Fiches-Revision — jamais versionnée,
# jamais publique (contenu dérivé des cours, sous copyright).
DOSSIER_DONNEES = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Fiches-Revision")
FICHIER_MEMOIRE = os.path.join(DOSSIER_DONNEES, "memoire_fiches.json")
# anciens emplacements, pour migration automatique
_CHEMINS_LEGACY = (
    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                 "memoire_psychodata.json"),
    "memoire_psychodata.json",
    os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                 "Fiches-Revision", "memoire_psychodata.json"),
)
# ancien dossier de données (avant renommage Fiches-Révision)
_ANCIEN_DOSSIER = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Fiches-Revision")
DOSSIER_RAINMETER = os.path.expanduser(
    "~").replace("\\", "/") + "/Documents/Rainmeter/Skins/Fiches-Revision/@Resources"


def _migrer_dossier():
    """Recopie l'ancien dossier %LOCALAPPDATA%\\Psychodata si nécessaire."""
    if not os.path.isdir(_ANCIEN_DOSSIER):
        return
    try:
        if not os.path.isdir(DOSSIER_DONNEES):
            import shutil
            shutil.copytree(_ANCIEN_DOSSIER, DOSSIER_DONNEES)
            return
        # l'ancien fichier mémoire est plus récent (mise à jour pendant
        # que l'ancienne version tournait) : on le récupère
        ancien = os.path.join(_ANCIEN_DOSSIER, "memoire_psychodata.json")
        if os.path.exists(ancien):
            if not os.path.exists(FICHIER_MEMOIRE) or \
                    os.path.getmtime(ancien) > os.path.getmtime(FICHIER_MEMOIRE):
                import shutil
                shutil.copy2(ancien, FICHIER_MEMOIRE)
    except OSError:
        pass


def _migrer_vers_local():
    """Déplace une base héritée d'un ancien emplacement vers LOCALAPPDATA."""
    if os.path.exists(FICHIER_MEMOIRE):
        return
    for ancien in _CHEMINS_LEGACY:
        if os.path.exists(ancien):
            os.makedirs(DOSSIER_DONNEES, exist_ok=True)
            with open(ancien, encoding="utf-8") as f:
                contenu = f.read()
            with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
                f.write(contenu)
            break


def charger():
    _migrer_dossier()
    _migrer_vers_local()
    if os.path.exists(FICHIER_MEMOIRE):
        with open(FICHIER_MEMOIRE, encoding="utf-8") as f:
            m = json.load(f)
    else:
        m = {"version": 1, "glossaire": {}, "auteurs": {},
             "densites": [], "journal": []}
    _migrer_ues(m)
    return m


def _migrer_ues(m):
    """Assure que chaque entrée porte une UE (« Général » par défaut)."""
    modifie = False
    for e in m.get("glossaire", {}).values():
        if "ue" not in e:
            e["ue"] = "Général"
            modifie = True
        e.setdefault("type", "definition")
    for e in m.get("auteurs", {}).values():
        if "ue" not in e:
            e["ue"] = "Général"
            modifie = True
    if modifie:
        try:
            sauvegarder(m)
        except Exception:
            pass


def sauvegarder(m):
    os.makedirs(DOSSIER_DONNEES, exist_ok=True)
    with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)


def exporter_rainmeter(dossier=None):
    """Exporte les stats du glossaire pour le skin Rainmeter.

    Rainmeter est ABANDONNÉ (phase 2) : ne fait plus rien, conservé
    uniquement pour la compatibilité avec les appels existants."""
    return
    m = charger()
    cible = dossier or DOSSIER_RAINMETER
    try:
        os.makedirs(cible, exist_ok=True)
    except OSError:
        return
    conf = sum(1 for t in m["glossaire"].values()
               if t.get("occurrences", 1) > 1)
    if m['journal']:
        nom = m['journal'][-1]['fichier']
        for suffixe in ('_fiche.docx', '_fiche', '.docx'):
            if nom.endswith(suffixe):
                nom = nom[: -len(suffixe)]
                break
        derniere = nom.replace('_', ' ')[:32]
    else:
        derniere = 'aucune'
    lignes = [
        f"Fiches={len(m['journal'])}",
        f"Derniere={derniere}",
        f"Termes={len(m['glossaire'])}",
        f"Confirmes={conf}",
        f"Auteurs={len(m['auteurs'])}",
    ]
    top = sorted(m["glossaire"].values(),
                 key=lambda e: -e.get("occurrences", 1))[:8]
    for i, e in enumerate(top, 1):
        d = e["definition"][:64] + ("..." if len(e["definition"]) > 64 else "")
        lignes.append(f"Gloss{i}={e['terme']} - {d}")
    for i in range(len(top) + 1, 9):
        lignes.append(f"Gloss{i}=")
    chemin = os.path.join(cible, "Stats.inc")
    with open(chemin, "w", encoding="utf-16") as f:
        f.write("[Variables]\n" + "\n".join(lignes) + "\n")


def rafraichir_rainmeter():
    """Rainmeter abandonné : ne fait plus rien (compatibilité)."""
    return
    exe = os.path.expandvars(r"%ProgramW6432%\Rainmeter\Rainmeter.exe")
    if os.path.exists(exe):
        try:
            subprocess.run([exe, "!Refresh", "Fiches-Revision"], timeout=10,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception:
            pass


def densite_fiche(data):
    """Nombre de caractères de contenu (proxy de la densité)."""
    n = 0
    for cote in ("recto", "verso"):
        for s in data.get(cote, []):
            n += len(json.dumps(s, ensure_ascii=False))
    return n


# ----------------------------------------------------------------------------
# Extraction de connaissances depuis une fiche
# ----------------------------------------------------------------------------
def extraire_connaissances(data):
    """Retourne (termes, auteurs) extraits des sections de la fiche."""
    termes, auteurs = [], []
    for cote in ("recto", "verso"):
        for s in data.get(cote, []):
            if s.get("type") == "table":
                cols = [c.lower() for c in s.get("colonnes", [])]
                for ligne in s.get("lignes", []):
                    # tableau type Terme/Définition
                    if len(ligne) == 2 and (not cols or
                                            "terme" in cols[0] or
                                            "definition" in cols[1]):
                        if 0 < len(ligne[0]) <= 60 and ligne[1].strip():
                            termes.append((ligne[0], ligne[1]))
                    # tableau type Auteur/Contribution
                    if len(ligne) >= 2 and (not cols or "auteur" in cols[0]):
                        auteurs.append((ligne[0], ligne[1]))
            elif s.get("type") == "liste":
                for it in s.get("items", []):
                    if isinstance(it, dict) and it.get("detail", "").strip():
                        termes.append((it["terme"], it["detail"]))
    return termes, auteurs


def enregistrer_fiche(data, nom_fichier, police=None, pages=2):
    """Enregistre une fiche dans la mémoire. Retourne les infos apprises."""
    m = charger()
    ue = (data.get("ue") or "Général").strip() or "Général"
    appris = {"nouveaux_termes": 0, "termes_confirmes": 0,
              "conflits": [], "ue": ue}

    termes, auteurs = extraire_connaissances(data)
    for terme, definition in termes:
        cle = terme.strip().lower()
        if not cle:
            continue
        fiche_nom = os.path.basename(nom_fichier)
        if cle in m["glossaire"]:
            entree = m["glossaire"][cle]
            entree["occurrences"] += 1
            if fiche_nom not in entree.get("fiches", []):
                entree.setdefault("fiches", []).append(fiche_nom)
            if definition.strip() != entree["definition"].strip():
                entree["variantes"] = list(set(
                    entree.get("variantes", []) + [definition.strip()]))[:3]
                appris["conflits"].append(
                    (terme, entree["definition"]))
            else:
                appris["termes_confirmes"] += 1
        else:
            m["glossaire"][cle] = {
                "terme": terme.strip(),
                "definition": definition.strip(),
                "fiches": [os.path.basename(nom_fichier)],
                "occurrences": 1,
                "ue": ue,
                "type": "definition",
                "maj": date.today().isoformat(),
            }
            appris["nouveaux_termes"] += 1

    for auteur, contribution in auteurs:
        cle = auteur.strip().lower()
        if cle:
            m["auteurs"][cle] = {
                "nom": auteur.strip(),
                "contribution": contribution,
                "ue": ue,
                "maj": date.today().isoformat(),
            }

    m["densites"].append({
        "fichier": os.path.basename(nom_fichier),
        "densite": densite_fiche(data),
        "police": police,
        "pages": pages,
        "date": date.today().isoformat(),
    })
    m["journal"].append({
        "fichier": os.path.basename(nom_fichier),
        "sections": len(data.get("recto", [])) + len(data.get("verso", [])),
        "police": police,
        "date": date.today().isoformat(),
    })

    sauvegarder(m)
    # Mise a jour du panneau Rainmeter si present
    try:
        exporter_rainmeter()
        rafraichir_rainmeter()
    except Exception:
        pass
    return appris


def suggere_police(data):
    """Suggère une police d'après la fiche la plus proche en densité.

    Seule une fiche qui a tenu sur 2 pages peut servir de référence.
    Au-delà de 25 % d'écart de densité, on renvoie None (trop différent).
    """
    m = charger()
    if not m["densites"]:
        return None
    dens = densite_fiche(data)
    candidats = [d for d in m["densites"]
                 if d["police"] and d.get("pages", 2) == 2]
    if not candidats:
        return None
    meilleur = min(candidats,
                   key=lambda d: abs(d["densite"] - dens) / max(dens, 1))
    ecart = abs(meilleur["densite"] - dens) / max(dens, 1)
    if ecart > 0.25:
        return None
    return meilleur["police"]


def verifier_coherence(data):
    """Signale les termes déjà connus dont la définition diffère."""
    m = charger()
    alertes = []
    termes, _ = extraire_connaissances(data)
    for terme, definition in termes:
        cle = terme.strip().lower()
        if cle in m["glossaire"] and \
           definition.strip() != m["glossaire"][cle]["definition"].strip():
            alertes.append((terme, m["glossaire"][cle]["definition"]))
    return alertes


# ----------------------------------------------------------------------------
# Classement par UE et injection manuelle de ressources
# ----------------------------------------------------------------------------
TYPES_VALIDES = ("definition", "concept", "auteur")


def par_ue(m=None):
    """Regroupe la mémoire par UE : {ue: {definitions, concepts, auteurs}}."""
    if m is None:
        m = charger()
    rep = {}
    for e in m["glossaire"].values():
        ue = e.get("ue", "Général")
        cle_type = "concepts" if e.get("type") == "concept" else "definitions"
        rep.setdefault(ue, {"definitions": [], "concepts": [], "auteurs": []})
        rep[ue][cle_type].append(e)
    for e in m["auteurs"].values():
        ue = e.get("ue", "Général")
        rep.setdefault(ue, {"definitions": [], "concepts": [], "auteurs": []})
        rep[ue]["auteurs"].append(e)
    for ue in rep:
        for t in rep[ue].values():
            t.sort(key=lambda e: -e.get("occurrences", 1))
    return rep


def injecter_ressource(ue, type_r, terme, definition):
    """Injecte manuellement une définition, un concept ou un auteur.

    Retourne ("nouveau"|"maj"|"invalide", message).
    """
    ue = (ue or "Général").strip() or "Général"
    type_r = (type_r or "").strip().lower()
    terme = (terme or "").strip()
    definition = (definition or "").strip()
    if type_r not in TYPES_VALIDES or not terme:
        return "invalide", f"type inconnu ({', '.join(TYPES_VALIDES)}) " \
                           f"ou terme vide"
    if type_r != "auteur" and not definition:
        return "invalide", "définition vide"

    m = charger()
    maj_date = date.today().isoformat()
    if type_r == "auteur":
        cle = terme.lower()
        if cle in m["auteurs"]:
            m["auteurs"][cle].update({"ue": ue, "maj": maj_date})
            if definition:
                m["auteurs"][cle]["contribution"] = definition
            retour = "maj"
        else:
            m["auteurs"][cle] = {"nom": terme, "contribution": definition,
                                 "ue": ue, "maj": maj_date, "source": "manuel"}
            retour = "nouveau"
    else:
        cle = terme.lower()
        if cle in m["glossaire"]:
            m["glossaire"][cle].update({"ue": ue, "type": type_r,
                                        "maj": maj_date})
            if definition:
                m["glossaire"][cle]["definition"] = definition
            retour = "maj"
        else:
            m["glossaire"][cle] = {
                "terme": terme, "definition": definition, "fiches": [],
                "occurrences": 1, "ue": ue, "type": type_r,
                "source": "manuel", "maj": maj_date,
            }
            retour = "nouveau"
    sauvegarder(m)
    try:
        exporter_rainmeter()
        rafraichir_rainmeter()
    except Exception:
        pass
    return retour, f"{type_r} « {terme} » ({retour}, UE {ue})"


def definir_ue(cle, ue, type_entree="definition"):
    """(Re)classe une entrée existante dans une UE."""
    ue = (ue or "Général").strip() or "Général"
    m = charger()
    if type_entree == "auteur":
        if cle.lower() in m["auteurs"]:
            m["auteurs"][cle.lower()]["ue"] = ue
            sauvegarder(m)
            return True
        return False
    if cle.lower() in m["glossaire"]:
        m["glossaire"][cle.lower()]["ue"] = ue
        if type_entree in TYPES_VALIDES:
            m["glossaire"][cle.lower()]["type"] = type_entree
        sauvegarder(m)
        return True
    return False


def modifier_entree(cle, terme=None, definition=None, ue=None):
    """Modifie manuellement une entrée du glossaire (nettoyage).

    Permet de corriger le terme (la clé suit le renommage), la définition
    et l'UE. Retourne True si l'entrée existe, False sinon.
    """
    m = charger()
    cle = (cle or "").strip().lower()
    if cle not in m["glossaire"]:
        return False
    e = m["glossaire"][cle]
    if terme is not None and terme.strip():
        nouveau = terme.strip()
        if nouveau.lower() != cle:
            del m["glossaire"][cle]
            e["terme"] = nouveau
            m["glossaire"][nouveau.lower()] = e
    if definition is not None:
        e["definition"] = definition.strip()
    if ue is not None and ue.strip():
        e["ue"] = ue.strip()
    e["maj"] = date.today().isoformat()
    e["source"] = "manuel"
    sauvegarder(m)
    return True


def supprimer_entree(cle, type_entree="definition"):
    """Supprime une entrée de la mémoire (contrôle qualité)."""
    m = charger()
    dico = m["auteurs"] if type_entree == "auteur" else m["glossaire"]
    if cle.lower() in dico:
        del dico[cle.lower()]
        sauvegarder(m)
        try:
            exporter_rainmeter()
            rafraichir_rainmeter()
        except Exception:
            pass
        return True
    return False


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------
def _bases_noms(noms_fichiers):
    """Noms normalisés (avec/sans extension) pour retrouver une fiche."""
    if isinstance(noms_fichiers, str):
        noms_fichiers = [noms_fichiers]
    bases = set()
    for n in noms_fichiers:
        if not n:
            continue
        b = os.path.basename(n)
        bases.add(b)
        bases.add(os.path.splitext(b)[0])
    return bases


def _nom_lie(nom, bases):
    b = os.path.basename(nom or "")
    return b in bases or os.path.splitext(b)[0] in bases


def entrees_liees_fiche(noms_fichiers, m=None):
    """Clés des entrées du glossaire liées à ces fiches (.docx/.json)."""
    if m is None:
        m = charger()
    bases = _bases_noms(noms_fichiers)
    return [cle for cle, e in m["glossaire"].items()
            if any(_nom_lie(f, bases) for f in e.get("fiches", []))]


def supprimer_fiche(noms_fichiers, avec_glossaire=False):
    """Supprime les traces d'une fiche dans la mémoire.

    `noms_fichiers` : un nom ou une liste de noms tels que stockés dans
    la mémoire (.docx et/ou .json de la fiche ; les noms sans extension
    sont aussi reconnus, l'historique mélange les deux).

    avec_glossaire=False : les entrées du glossaire liées sont CONSERVÉES
    et simplement détachées (fiches/occurrences mises à jour).
    avec_glossaire=True : ces entrées sont SUPPRIMÉES du glossaire.

    Les lignes du journal et des densités de la fiche sont retirées dans
    les deux cas. Retourne (nb_entrees_liees, nb_entrees_supprimees).
    """
    bases = _bases_noms(noms_fichiers)
    m = charger()
    liees, supprimees = 0, 0
    if avec_glossaire:
        cles = [cle for cle, e in m["glossaire"].items()
                if any(_nom_lie(f, bases) for f in e.get("fiches", []))]
        for cle in cles:
            del m["glossaire"][cle]
        liees = supprimees = len(cles)
    else:
        for e in m["glossaire"].values():
            fiches = e.get("fiches", [])
            retirees = [f for f in fiches if _nom_lie(f, bases)]
            if retirees:
                liees += 1
                e["fiches"] = [f for f in fiches if f not in retirees]
                e["occurrences"] = max(
                    0, e.get("occurrences", 1) - len(retirees))
    m["journal"] = [j for j in m.get("journal", [])
                    if not _nom_lie(j.get("fichier"), bases)]
    m["densites"] = [d for d in m.get("densites", [])
                     if not _nom_lie(d.get("fichier"), bases)]
    sauvegarder(m)
    return liees, supprimees


def main():
    ap = argparse.ArgumentParser(description="Mémoire de Fiches-Revision")
    ap.add_argument("--enregistrer", metavar="FICHE.json")
    ap.add_argument("--police", type=float, default=None)
    ap.add_argument("--pages", type=int, default=2)
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--glossaire", nargs="?", const="__all__", default=None)
    args = ap.parse_args()

    if args.enregistrer:
        with open(args.enregistrer, encoding="utf-8") as f:
            data = json.load(f)
        appris = enregistrer_fiche(data, args.enregistrer, args.police,
                                   args.pages)
        print(f"OK : fiche enregistrée dans la mémoire")
        print(f"    nouveaux termes    : {appris['nouveaux_termes']}")
        print(f"    termes confirmés   : {appris['termes_confirmes']}")
        if appris["conflits"]:
            print(f"    définitions divergentes : {', '.join(appris['conflits'])}")
        sug = suggere_police(data)
        if sug:
            print(f"    police suggérée pour une fiche de cette densité : {sug}")
        return

    if args.stats:
        m = charger()
        print("=== MÉMOIRE PSYCHODATA ===")
        print(f"fiches enregistrées : {len(m['journal'])}")
        print(f"termes au glossaire : {len(m['glossaire'])}")
        print(f"auteurs connus      : {len(m['auteurs'])}")
        conf = sum(1 for t in m["glossaire"].values()
                   if t.get("occurrences", 1) > 1)
        print(f"termes confirmés 2x+: {conf}")
        print("historique :")
        for j in m["journal"][-8:]:
            print(f"  {j['date']}  {j['fichier']}  "
                  f"(police {j.get('police')}, {j['sections']} sections)")
        return

    if args.glossaire:
        m = charger()
        if args.glossaire == "__all__":
            for cle in sorted(m["glossaire"]):
                e = m["glossaire"][cle]
                print(f"{e['terme']:35s} {e['definition'][:80]}"
                      f"{'  [+' + str(e['occurrences'] - 1) + 'x confirmé]' if e['occurrences'] > 1 else ''}")
        else:
            e = m["glossaire"].get(args.glossaire.lower())
            print(json.dumps(e, ensure_ascii=False, indent=2) if e
                  else f"terme inconnu : {args.glossaire}")
        return

    ap.print_help()


if __name__ == "__main__":
    main()
