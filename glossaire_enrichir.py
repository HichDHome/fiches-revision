# -*- coding: utf-8 -*-
"""Enrichit les entrées de l’Encyclo avec du contenu Wikipédia.

Pour chaque terme du glossaire, ce module peut produire :

- une **définition concise** (`definition_concise`), courte, destinée aux
  fiches de révision ;
- un **article complet illustré** stocké en local : texte intégral de
  l’article, image téléchargée dans ``%LOCALAPPDATA%\\Fiches-Revision\\
  glossaire_images`` et lien vers la page Wikipédia.

Les champs ajoutés à une entrée sont ``definition_concise``, ``concise_titre``,
``article``, ``article_titre``, ``article_image``, ``article_url`` et les
dates ``*_maj``. La définition et l’UE existantes ne sont jamais modifiées.

Module sans dépendance graphique ; l’interface l’appelle dans un thread.
"""
import json
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date

import memoire
from wikipedia_suggestions import _get_json, resume

UA_IMAGE = {"User-Agent": "Fiches-RevisionPanel/1.0 (glossaire local, usage personnel)"}


def dossier_images():
    """Dossier local des images du glossaire (créé à la première image)."""
    return os.path.join(memoire.DOSSIER_DONNEES, "glossaire_images")


def chemin_image(nom_fichier):
    """Chemin absolu d’une image du glossaire, ou None si absent."""
    if not nom_fichier:
        return None
    return os.path.join(dossier_images(), nom_fichier)


def _slug(titre):
    return titre.strip().replace(" ", "_")


def _nom_fichier_image(titre, url, suffixe=""):
    """Nom de fichier local sûr pour l’image d’un article."""
    base = unicodedata.normalize("NFKD", titre)
    base = "".join(c for c in base if not unicodedata.combining(c))
    base = re.sub(r"[^A-Za-z0-9]+", "_", base).strip("_").lower() or "article"
    extension = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
    if extension not in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"}:
        extension = ".jpg"
    return f"{base}{suffixe}{extension}"


def _telecharger_image(url, titre, suffixe=""):
    """Télécharge l’image dans le dossier local ; retourne son nom de fichier."""
    nom = _nom_fichier_image(titre, url, suffixe)
    destination = os.path.join(dossier_images(), nom)
    if os.path.exists(destination):
        return nom
    os.makedirs(dossier_images(), exist_ok=True)
    req = urllib.request.Request(url, headers=UA_IMAGE)
    with urllib.request.urlopen(req, timeout=15) as reponse:
        donnees = reponse.read()
    with open(destination, "wb") as f:
        f.write(donnees)
    return nom


def _cle_pixabay():
    """Clé API Pixabay : variable d’environnement ou paramètre local.

    La clé se configure sans la versionner, soit par la variable
    ``PIXABAY_API_KEY``, soit par la clé ``pixabay_api_key`` de
    ``parametres.json`` dans le dossier de données.
    """
    cle = os.environ.get("PIXABAY_API_KEY", "").strip()
    if cle:
        return cle
    chemin = os.path.join(memoire.DOSSIER_DONNEES, "parametres.json")
    try:
        with open(chemin, encoding="utf-8") as f:
            return (json.load(f).get("pixabay_api_key") or "").strip()
    except Exception:
        return ""


def images_pixabay(terme, maximum=3):
    """Retourne la liste de ``(url, nom_fichier_local)`` Pixabay pour le terme.

    La première image garde le nom de fichier historique (sans suffixe) pour
    réutiliser les fichiers déjà téléchargés ; les suivantes sont suffixées.
    """
    cle = _cle_pixabay()
    if not cle:
        return []
    requete = urllib.parse.urlencode({
        "key": cle, "q": terme, "image_type": "photo",
        "orientation": "vertical", "safesearch": "true",
        "per_page": maximum,
    })
    d = _get_json("https://pixabay.com/api/?" + requete)
    resultats = []
    for index, hit in enumerate((d.get("hits") or [])[:maximum]):
        url = (hit.get("webformatURL") or hit.get("largeImageURL")
               or hit.get("previewURL"))
        if not url:
            continue
        suffixe = "" if index == 0 else f"_{index + 1}"
        try:
            nom = _telecharger_image(url, terme, suffixe)
        except Exception:
            continue
        resultats.append((url, nom))
    return resultats


def image_pixabay(terme):
    """Retourne ``(url, nom_fichier_local)`` du premier visuel Pixabay.

    ``(None, None)`` si la clé manque, si aucun visuel ne correspond ou en
    cas d’erreur réseau.
    """
    try:
        resultats = images_pixabay(terme, maximum=1)
    except Exception:
        return None, None
    return resultats[0] if resultats else (None, None)


def _premieres_phrases(texte, max_caracteres=320):
    """Extrait les premières phrases d’un résumé sans dépasser la limite."""
    texte = (texte or "").strip()
    if len(texte) <= max_caracteres:
        return texte
    coupe = texte[:max_caracteres]
    points = [coupe.rfind(". "), coupe.rfind("! "), coupe.rfind("? ")]
    point = max(points)
    if point >= 120:
        return coupe[:point + 1].strip()
    return coupe.rstrip() + "…"


def definition_concise(terme):
    """Retourne (titre_canonique, définition concise) pour les fiches.

    Utilise le résumé Wikipédia filtré psychologie du module central ;
    lève une exception si aucun article pertinent n’est trouvé.
    """
    titre_canonique, extrait = resume(terme)
    concise = _premieres_phrases(extrait)
    if not concise:
        raise ValueError("résumé vide")
    return titre_canonique, concise


def article_complet(terme):
    """Retourne le contenu complet d’un article Wikipédia, image incluse.

    Résultat : dict avec ``titre``, ``texte``, ``image`` (nom de fichier
    local ou None), ``image_url`` et ``url`` (page Wikipédia).
    """
    slug = _slug(terme)
    d = _get_json(
        "https://fr.wikipedia.org/w/api.php?action=query"
        "&prop=extracts|pageimages&explaintext=1"
        "&piprop=original|thumbnail&pithumbsize=640"
        "&format=json&redirects=1&titles="
        + urllib.parse.quote(slug))
    pages = (d.get("query") or {}).get("pages") or {}
    page = next(iter(pages.values()), {})
    texte = (page.get("extract") or "").strip()
    if not texte:
        raise ValueError("article introuvable ou vide")
    titre_canonique = page.get("title") or terme
    url_article = ("https://fr.wikipedia.org/wiki/"
                   + urllib.parse.quote(titre_canonique.replace(" ", "_")))

    # Le visuel Pixabay est privilégié ; l’image Wikipédia sert de repli.
    image_url = None
    nom_image = None
    source_image = None
    try:
        url_pixabay, nom_pixabay = image_pixabay(terme)
    except Exception:
        url_pixabay, nom_pixabay = None, None
    if nom_pixabay:
        nom_image, image_url, source_image = nom_pixabay, url_pixabay, "pixabay"
    else:
        image = page.get("original") or page.get("thumbnail") or {}
        image_url = image.get("source")
        if image_url:
            try:
                nom_image = _telecharger_image(image_url, titre_canonique)
                source_image = "wikipedia"
            except Exception:
                nom_image = None
    return {"titre": titre_canonique, "texte": texte, "image": nom_image,
            "image_url": image_url, "image_source": source_image,
            "url": url_article}


def enrichir_entree(cle, entree, avec_article=True):
    """Enrichit une entrée du glossaire ; retourne les champs écrits.

    La définition concise est toujours tentée. L’article complet illustré
    est optionnel ; son échec n’empêche pas la définition concise d’être
    enregistrée. Les exceptions réseau sont propagées à l’appelant qui
    pourra les compter sans interrompre le reste du glossaire.
    """
    terme = (entree.get("terme") or cle).strip()
    titre_canonique, concise = definition_concise(terme)
    champs = {
        "definition_concise": concise,
        "concise_titre": titre_canonique,
        "concise_maj": date.today().isoformat(),
    }
    if avec_article:
        try:
            article = article_complet(terme)
        except Exception:
            article = None
        if article:
            champs.update({
                "article": article["texte"],
                "article_titre": article["titre"],
                "article_image": article["image"],
                "article_image_source": article.get("image_source"),
                "article_url": article["url"],
                "article_maj": date.today().isoformat(),
            })
    memoire.maj_contenu_glossaire(cle, champs)
    return champs


def illustrer_entree(cle, entree):
    """Met à jour les visuels Pixabay d’une entrée du glossaire.

    Stocke jusqu’à trois images dans ``article_images`` (galerie) et garde
    ``article_image`` pour la première, sans retoucher aux textes. Retourne
    True si au moins une image a été enregistrée.
    """
    terme = (entree.get("terme") or cle).strip()
    try:
        visuels = images_pixabay(terme, maximum=3)
    except Exception:
        return False
    if not visuels:
        return False
    noms = [nom for _, nom in visuels]
    memoire.maj_contenu_glossaire(cle, {
        "article_image": noms[0],
        "article_images": noms,
        "article_image_source": "pixabay",
        "article_image_url": visuels[0][0],
        "image_maj": date.today().isoformat(),
    })
    return True


def _cles_glossaire(entrees):
    return sorted(entrees,
                  key=lambda c: (entrees[c].get("terme") or c).lower())


def _map_travaux(travail, cles, workers, on_resultat=None):
    """Exécute `travail(cle)` et retourne les résultats dans l’ordre des clés.

    Avec `workers` > 1, les appels réseau partent en parallèle ; les
    résultats sont tout de même consommés dans l’ordre pour que la
    progression reste lisible. `on_resultat(index, resultat)` est appelé à
    chaque résultat consommé.
    """
    if workers <= 1:
        resultats = []
        for index, cle in enumerate(cles, start=1):
            resultat = travail(cle)
            resultats.append(resultat)
            if on_resultat:
                on_resultat(index, resultat)
        return resultats
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=workers) as pool:
        resultats = []
        for index, resultat in enumerate(pool.map(travail, cles), start=1):
            resultats.append(resultat)
            if on_resultat:
                on_resultat(index, resultat)
        return resultats


def illustrer_glossaire(progression=None, pause=0.2, workers=1):
    """Ajoute un visuel Pixabay à toutes les entrées, sans refaire les textes.

    Utile pour enrichir les images d’un glossaire déjà enrichi. Retourne un
    dict de statistiques ; une entrée en échec ne bloque pas les autres.
    """
    m = memoire.charger()
    entrees = m.get("glossaire") or {}
    cles = _cles_glossaire(entrees)
    stats = {"images": 0, "sans_visuel": 0, "echecs": []}

    def travail(cle):
        try:
            if illustrer_entree(cle, entrees[cle]):
                return cle, "image", None
            return cle, "sans", None
        except Exception as ex:
            return cle, "echec", ex

    def consommer(index, resultat):
        cle, statut, donnees = resultat
        terme = entrees[cle].get("terme") or cle
        if statut == "echec":
            stats["echecs"].append({"cle": cle, "terme": terme,
                                    "erreur": str(donnees)})
        elif statut == "image":
            stats["images"] += 1
        else:
            stats["sans_visuel"] += 1
        if progression:
            progression(index, len(cles), terme)
        if pause and index < len(cles):
            time.sleep(pause)

    _map_travaux(travail, cles, workers, consommer)
    return stats


def enrichir_glossaire(avec_article=True, progression=None, pause=0.3,
                       workers=1, seulement_manquant=False):
    """Enrichit les entrées du glossaire (def concise + article illustré).

    `progression(index, total, terme)` est appelé après chaque entrée.
    `workers` parallélise les appels réseau ; les écritures en mémoire sont
    sérialisées par un verrou. `seulement_manquant=True` saute les entrées
    qui ont déjà une définition concise et un article. Une entrée en échec
    est collectée dans `stats["echecs"]` sans interrompre la boucle.
    """
    m = memoire.charger()
    entrees = m.get("glossaire") or {}
    cles = _cles_glossaire(entrees)
    stats = {"traitees": 0, "concises": 0, "articles": 0, "deja": 0,
             "echecs": []}

    def travail(cle):
        entree = entrees[cle]
        if (seulement_manquant and entree.get("definition_concise")
                and entree.get("article")):
            return cle, "deja", None
        try:
            champs = enrichir_entree(cle, entree, avec_article=avec_article)
        except Exception as ex:
            return cle, "echec", ex
        return cle, "ok", champs

    def consommer(index, resultat):
        cle, statut, donnees = resultat
        terme = entrees[cle].get("terme") or cle
        if statut == "echec":
            stats["echecs"].append({"cle": cle, "terme": terme,
                                    "erreur": str(donnees)})
        elif statut == "deja":
            stats["deja"] += 1
        else:
            stats["traitees"] += 1
            stats["concises"] += 1
            if "article" in donnees:
                stats["articles"] += 1
        if progression:
            progression(index, len(cles), terme)
        if pause and index < len(cles):
            time.sleep(pause)

    _map_travaux(travail, cles, workers, consommer)
    return stats


_VARIANTES_ACCENTS = {
    "a": "aàâä", "e": "eéèêë", "i": "iîï", "o": "oôö",
    "u": "uùûü", "c": "cç", "y": "yÿ",
}


def _regex_terme(terme):
    """Regex insensible à la casse et aux accents pour un terme donné."""
    parties = []
    for caractere in unicodedata.normalize("NFKD", terme):
        if unicodedata.combining(caractere):
            continue
        variantes = _VARIANTES_ACCENTS.get(caractere.lower())
        if variantes and caractere.isalpha():
            parties.append(f"[{variantes}]")
        else:
            parties.append(re.escape(caractere))
    return re.compile("".join(parties), re.IGNORECASE)


def occurrences_termes(texte, termes):
    """Occurrences non chevauchantes de ``termes`` dans ``texte``.

    `termes` est une liste de ``(cle, terme)``. Chaque résultat est un tuple
    ``(debut, fin, terme, cle)``, trié par position ; les correspondances qui
    se chevauchent sont résolues en gardant la plus longue. La casse et les
    accents sont ignorés, les positions restent celles du texte original.
    """
    trouvailles = []
    for cle, terme in termes:
        terme = terme.strip()
        if len(terme) < 3:
            continue
        for m in _regex_terme(terme).finditer(texte):
            trouvailles.append((m.start(), m.end(), terme, cle))
    trouvailles.sort(key=lambda t: (t[0], -(t[1] - t[0])))
    resultat = []
    fin_occurrence = -1
    for debut, fin, terme, cle in trouvailles:
        if debut >= fin_occurrence:
            resultat.append((debut, fin, terme, cle))
            fin_occurrence = fin
    return resultat


def entrees_liees(texte, glossaire, maximum=8):
    """Termes du glossaire mentionnés dans ``texte`` (sommaire à liens).

    Retourne la liste de ``(cle, terme)`` dans l’ordre d’apparition, sans
    doublon, limitée à `maximum` entrées.
    """
    if not texte or not glossaire:
        return []
    termes = [(cle, (e.get("terme") or "")) for cle, e in glossaire.items()]
    vus = set()
    lien = []
    for _, _, terme, cle in occurrences_termes(texte, termes):
        if cle not in vus:
            vus.add(cle)
            lien.append((cle, terme))
    return lien[:maximum]
