# -*- coding: utf-8 -*-
"""Tests headless de l’enrichissement de l’Encyclo (réseau simulé)."""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-enrichir-")
# Isoler de la configuration réelle de la machine : la clé Pixabay peut être
# définie dans l'environnement utilisateur, ce qui rendrait le test
# « Pixabay inactif sans clé » dépendant de la config de l'utilisateur.
os.environ.pop("PIXABAY_API_KEY", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import memoire
import glossaire_enrichir
import psychologie

# ---------------------------------------------------------- phrases concises
court = "La conscience est la faculté de se connaître."
assert glossaire_enrichir._premieres_phrases(court) == court
long = ("La psychanalyse est une théorie de l’inconscient. " * 20).strip()
concise = glossaire_enrichir._premieres_phrases(long, max_caracteres=120)
assert len(concise) <= 120
assert concise.endswith(".") or concise.endswith("…")
print("OK découpage de la définition concise à la phrase")

# ------------------------------------------------- mise à jour de la mémoire
memoire.sauvegarder({"glossaire": {
    "conscience": {"terme": "Conscience", "definition": "Définition longue "
                   "d'origine.", "ue": "Psychologie Cognitive", "fiches": [],
                   "occurrences": 2},
}, "auteurs": {}, "journal": []})
assert memoire.maj_contenu_glossaire(
    "conscience", {"definition_concise": "Concise.", "article": "Article."})
entree = memoire.charger()["glossaire"]["conscience"]
assert entree["definition_concise"] == "Concise."
assert entree["article"] == "Article."
assert entree["definition"] == "Définition longue d'origine."
assert entree["ue"] == "Psychologie Cognitive"
assert entree["occurrences"] == 2
assert memoire.maj_contenu_glossaire("inconnu", {"article": "x"}) is False
print("OK enrichissement sans altérer définition, UE ni occurrences")

# ------------------------------------------------------------ réseau simulé
def faux_resume(titre):
    return titre, ("La cognition est l’ensemble des processus psychiques "
                   "de connaissance. " + "Détail complémentaire. " * 30)


def faux_get_json(url):
    assert "action=query" in url
    return {"query": {"pages": {"1": {
        "title": "Cognition",
        "extract": "Article complet de cognition. "
        "Avec plusieurs paragraphes.",
        "original": {"source": "https://example.test/cognition.jpg"},
    }}}}


glossaire_enrichir.resume = faux_resume
glossaire_enrichir._get_json = faux_get_json
def faux_telecharger(url, titre, suffixe=""):
    return "cognition" + suffixe + ".jpg"


glossaire_enrichir._telecharger_image = faux_telecharger

champs = glossaire_enrichir.enrichir_entree(
    "cognition", {"terme": "Cognition", "definition": "Longue définition.",
                  "ue": "Psychologie Cognitive"})
assert champs["definition_concise"].startswith("La cognition")
assert len(champs["definition_concise"]) <= 320
assert champs["article"].startswith("Article complet")
assert champs["article_image"] == "cognition.jpg"
assert champs["article_url"].endswith("Cognition")
stocke = memoire.charger()["glossaire"].get("cognition")
# L’entrée était absente : la mise à jour ne doit pas la créer.
assert stocke is None
print("OK enrichissement d’une entrée, sans création si absente")

memoire.injecter_ressource("Psychologie Cognitive", "definition",
                           "Cognition", "Longue définition.")
stats = glossaire_enrichir.enrichir_glossaire(pause=0)
assert stats["traitees"] >= 1
assert stats["concises"] >= 1
assert stats["articles"] >= 1
assert stats["echecs"] == []
entree = [e for e in memoire.charger()["glossaire"].values()
          if e["terme"] == "Cognition"][0]
assert entree["definition"] == "Longue définition."
assert entree["definition_concise"]
assert entree["article"]
print("OK enrichissement global du glossaire en réseau simulé")

# ------------------------------------------------- échec sans interruption
def resume_en_echec(titre):
    if "Cassé" in titre:
        raise ValueError("article hors sujet psychologie")
    return faux_resume(titre)


glossaire_enrichir.resume = resume_en_echec
memoire.injecter_ressource("Général", "definition", "Cassé",
                           "Définition de l’entrée en échec.")
progression = []
stats = glossaire_enrichir.enrichir_glossaire(
    avec_article=False,
    progression=lambda i, total, t: progression.append((i, total, t)),
    pause=0)
assert len(stats["echecs"]) == 1
assert stats["echecs"][0]["terme"] == "Cassé"
assert stats["traitees"] >= 1
assert progression and progression[-1][0] == progression[-1][1]
entree_cassee = [e for e in memoire.charger()["glossaire"].values()
                 if e["terme"] == "Cassé"][0]
assert "definition_concise" not in entree_cassee
print("OK une entrée en échec ne bloque pas les autres")

# ------------------------------------- la concise est priorisée pour les fiches
profil = {"termes": {psychologie.normaliser("Cognition"): {
    "definition": "Longue définition.",
    "definition_concise": "Définition concise pour la fiche.",
}}}
assert psychologie.definition_connue("Cognition", profil) == \
    "Définition concise pour la fiche."
profil_sans_concise = {"termes": {psychologie.normaliser("Cognition"): {
    "definition": "Longue définition."}}}
assert psychologie.definition_connue("Cognition", profil_sans_concise) == \
    "Longue définition."
print("OK la définition concise est priorisée pour les fiches")

# ------------------------------------------------------------ Pixabay
assert glossaire_enrichir._cle_pixabay() == ""
assert glossaire_enrichir.image_pixabay("Cognition") == (None, None)
print("OK Pixabay inactif sans clé")

glossaire_enrichir._cle_pixabay = lambda: "cle-de-test"


def faux_get_json_pixabay(url):
    if "pixabay.com" in url:
        return {"hits": [{"webformatURL": "https://example.test/pixabay.jpg"}]}
    return faux_get_json(url)


glossaire_enrichir._get_json = faux_get_json_pixabay
url, nom = glossaire_enrichir.image_pixabay("Cognition")
assert url == "https://example.test/pixabay.jpg"
assert nom == "cognition.jpg"
print("OK recherche d’image Pixabay en réseau simulé")

champs = glossaire_enrichir.enrichir_entree(
    "memoire", {"terme": "Mémoire", "definition": "Longue."})
assert champs["article_image_source"] == "pixabay"
assert champs["article_image"] == "cognition.jpg"
print("OK le visuel Pixabay est privilégié pour l’article illustré")


def faux_get_json_sans_pixabay(url):
    if "pixabay.com" in url:
        return {"hits": []}
    return faux_get_json(url)


glossaire_enrichir._get_json = faux_get_json_sans_pixabay
champs = glossaire_enrichir.enrichir_entree(
    "attention", {"terme": "Attention", "definition": "Longue."})
assert champs["article_image_source"] == "wikipedia"
print("OK repli sur l’image Wikipédia sans résultat Pixabay")

# ------------------------------------- passe visuelle seule (Pixabay)
glossaire_enrichir._get_json = faux_get_json_pixabay
avant = [e for e in memoire.charger()["glossaire"].values()
         if e["terme"] == "Cognition"][0]
texte_avant = avant.get("article")
stats = glossaire_enrichir.illustrer_glossaire(pause=0)
assert stats["images"] >= 1
apres = [e for e in memoire.charger()["glossaire"].values()
         if e["terme"] == "Cognition"][0]
assert apres["article_image_source"] == "pixabay"
assert apres.get("article") == texte_avant
print("OK passe visuelle Pixabay sans modifier les textes")

# ------------------------------------- parallélisation et reprise incrémentale
glossaire_enrichir._get_json = faux_get_json
glossaire_enrichir.resume = faux_resume
stats = glossaire_enrichir.enrichir_glossaire(
    avec_article=False, workers=2, pause=0)
assert stats["traitees"] >= 1
assert stats["echecs"] == []
stats = glossaire_enrichir.enrichir_glossaire(
    avec_article=True, workers=2, seulement_manquant=True, pause=0)
# « Conscience » n’a pas d’article : elle est retentée, les autres sont sautées.
assert stats["deja"] >= 1
print("OK enrichissement parallèle et reprise des seuls manquants")

# ------------------------------------------------- dialogue article en grand
import flet as ft
from fiche_flet import encyclo


class FakePage:
    def __init__(self):
        self.stack = []
        self.mises_a_jour = 0

    def show_dialog(self, dlg):
        self.stack.append(dlg)

    def pop_dialog(self):
        if self.stack:
            self.stack.pop()

    def update(self):
        self.mises_a_jour += 1


def types_recursifs(ctrl):
    types = [type(ctrl).__name__]
    content = getattr(ctrl, "content", None)
    if content is not None and not isinstance(content, str):
        types += types_recursifs(content)
    for sous in getattr(ctrl, "controls", None) or []:
        types += types_recursifs(sous)
    return types


def collecter(ctrl, attr, resultat):
    for s in getattr(ctrl, attr, None) or []:
        resultat.append(s)
    content = getattr(ctrl, "content", None)
    if content is not None and not isinstance(content, str):
        collecter(content, attr, resultat)
    for sous in getattr(ctrl, "controls", None) or []:
        collecter(sous, attr, resultat)


page = FakePage()
page.stack.append("dialogue")
dossier = glossaire_enrichir.dossier_images()
os.makedirs(dossier, exist_ok=True)
nom_image = "test_article.png"
with open(os.path.join(dossier, nom_image), "wb") as f:
    f.write(b"\x89PNG\r\n\x1a\n")  # contenu factice : seul le chemin compte
entree = {"terme": "Cognition", "article": "Article complet de test.",
          "article_image": nom_image,
          "article_url": "https://fr.wikipedia.org/wiki/Cognition"}
dlg = encyclo.dialogue_article(page, "cognition", entree,
                               ouvrir_url=lambda u: None,
                               generer=lambda: None)
assert dlg.title.value == "Cognition"
assert "Image" in types_recursifs(dlg)
assert [b.content for b in dlg.actions] == ["Ouvrir sur Wikipédia", "Fermer"]
dlg.actions[-1].on_click(None)
assert page.stack == []
print("OK dialogue article en grand avec image et actions")

entree_sans = {"terme": "Sans article", "definition": "Définition courte."}
dlg2 = encyclo.dialogue_article(page, "sans", entree_sans,
                                generer=lambda: None)
textes_actions = [b.content for b in dlg2.actions]
assert "Générer l’article illustré" in textes_actions
assert "Image" not in types_recursifs(dlg2)
print("OK dialogue sans article propose la génération")

# ------------------------------------- sommaire à liens et mentions cliquables
glossaire_test = {
    "cognition": {"terme": "Cognition"},
    "memoire": {"terme": "Mémoire"},
    "autre": {"terme": "Sans rapport"},
}
occ = glossaire_enrichir.occurrences_termes(
    "La Mémoire et la memoire.", [("m", "Mémoire")])
assert len(occ) == 2
occ = glossaire_enrichir.occurrences_termes(
    "psychologie cognitive",
    [("a", "psychologie"), ("b", "psychologie cognitive")])
assert len(occ) == 1 and occ[0][3] == "b"
liens = glossaire_enrichir.entrees_liees(
    "La cognition utilise la memoire.", glossaire_test)
assert [c for c, _ in liens] == ["cognition", "memoire"]
print("OK détection des termes du glossaire (accents, chevauchements)")

assert encyclo._paragraphes("Un.\n\nDeux.") == ["Un.", "Deux."]
texte_long = "\n".join(f"phrase numero {i} avec du contenu"
                       for i in range(60))
assert len(encyclo._paragraphes(texte_long)) == 60
spans = encyclo._texte_avec_liens(
    "La cognition et la memoire.", {"memoire": {"terme": "Mémoire"}},
    naviguer=lambda c: None)
liens_spans = [s for s in spans if s.on_click is not None]
assert len(liens_spans) == 1 and liens_spans[0].text == "memoire"
print("OK paragraphes aérés et spans cliquables")

navigations = []
entree_galerie = {
    "terme": "Cognition",
    "article": "La cognition mobilise la mémoire. La mémoire est centrale.",
    "article_images": [nom_image],
}
dlg3 = encyclo.dialogue_article(
    page, "cognition", entree_galerie, naviguer=navigations.append,
    glossaire=glossaire_test)
assert types_recursifs(dlg3).count("Image") == 1
textes_boutons = []


def collecter_boutons(ctrl):
    if isinstance(ctrl, ft.TextButton):
        textes_boutons.append(ctrl.content)
    content = getattr(ctrl, "content", None)
    if content is not None and not isinstance(content, str):
        collecter_boutons(content)
    for sous in getattr(ctrl, "controls", None) or []:
        collecter_boutons(sous)


collecter_boutons(dlg3)
assert "Mémoire" in textes_boutons
tous_spans = []
collecter(dlg3, "spans", tous_spans)
liens_spans = [s for s in tous_spans if s.on_click is not None]
assert liens_spans
liens_spans[0].on_click(None)
assert navigations
print("OK galerie, sommaire à liens et navigation entre entrées")

# ------------------------------------------------------- personnalisation
from fiche_flet import personnalisation
import icones
import parametres

page3 = FakePage()
enregistrements = []
dlg_p = personnalisation.dialogue_personnalisation(
    page3, sur_enregistrement=lambda: enregistrements.append(True))
assert dlg_p in page3.stack
options = dlg_p.content.controls[2].controls
cles_options = list(icones.ICONES)
assert len(options) == len(cles_options)
icones_radio = [o.content.controls[0] for o in options]
index_courant = cles_options.index(icones.cle_icone())
assert icones_radio[index_courant].icon == ft.Icons.RADIO_BUTTON_CHECKED
autre_index = (index_courant + 1) % len(options)
options[autre_index].on_click(None)
assert icones_radio[autre_index].icon == ft.Icons.RADIO_BUTTON_CHECKED
assert icones_radio[index_courant].icon == ft.Icons.RADIO_BUTTON_UNCHECKED
dlg_p.content.controls[0].value = "Mon App Test"
actions = {b.content: b for b in dlg_p.actions}
actions["Enregistrer"].on_click(None)
p = parametres.charger()
assert p["nom_app"] == "Mon App Test"
assert p["icone"] == cles_options[autre_index]
assert enregistrements and not page3.stack
print("OK boutons d’option d’icône et enregistrement de la personnalisation")

# ------------------------------------------------- agrégation recherche Wikipédia
res_fake = {
    "wikipedia_fr": [{"titre": "A", "texte": "Texte A", "url": "http://a"}],
    "wikidata": [{"titre": "B", "texte": "Texte B", "url": "http://b"}],
}
items = encyclo.agreger_resultats_recherche(res_fake)
assert len(items) == 2
assert {i["source"] for i in items} == {"wikipedia_fr", "wikidata"}
assert items[0]["titre"] == "A"
assert res_fake["wikipedia_fr"][0].get("source") is None  # original non muté
assert encyclo.agreger_resultats_recherche({}) == []
print("OK agrégation des résultats de recherche par source")

print("TOUS LES TESTS ENRICHIR SONT PASSÉS")
