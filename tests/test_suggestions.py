# -*- coding: utf-8 -*-
"""Test headless : suggestions Wikipédia quand l'article exact est introuvable."""
import os
import sys
import tempfile
import threading
from types import SimpleNamespace

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-sugg-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft
import wikipedia_suggestions as ws
from fiche_flet import editeur


# --- 1. parsing des API (simulées) ----------------------------------------
def faux_get_json(url):
    if "w/api.php" in url:
        return {"query": {"search": [
            {"title": "Article proche",
             "snippet": "Du <span class=\"searchmatch\">texte</span> de psychologie pertinent"},
            {"title": "Autre article", "snippet": "Autre <b>extrait</b> de psychologie"},
        ]}}
    return {"title": "Article proche", "extract": "Extrait psychologie de l'article."}


ws._get_json = faux_get_json
sugg = ws.rechercher_articles("TermeInconnu")
assert sugg == [("Article proche", "Du texte de psychologie pertinent"),
                ("Autre article", "Autre extrait de psychologie")], sugg
assert ws.resume("Article proche") == (
    "Article proche", "Extrait psychologie de l'article.")
print("OK parsing recherche + résumé Wikipédia")

# extraction du titre depuis différents liens
cas = {
    "https://fr.wikipedia.org/wiki/Neuroanatomie": "Neuroanatomie",
    "https://fr.wikipedia.org/wiki/William_James_(psychologue)":
        "William James (psychologue)",
    "fr.wikipedia.org/wiki/Synapse?oldformat=true": "Synapse",
    "https://fr.wikipedia.org/w/index.php?title=Neurochimie&oldid=123":
        "Neurochimie",
    "https://fr.wikipedia.org/wiki/Neurochimie%20UE": "Neurochimie UE",
    "Terme brut": "Terme brut",
    "": "",
    "https://example.com/foo": "",
}
for lien, attendu in cas.items():
    obtenu = ws.titre_depuis_lien(lien)
    assert obtenu == attendu, (lien, obtenu)
print("OK extraction du titre depuis un lien Wikipédia")

# analyse des biographies Wikipédia
from wikipedia_suggestions import analyser_biographie
wundt = ("Wilhelm Wundt, né Wilhelm Maximilian Wundt le 16 août 1832 à Neckarau "
         "et mort le 31 août 1920 à Grossbothen, est un psychologue et un "
         "philosophe allemand.")
suffixe, net = analyser_biographie(wundt)
assert suffixe == "(1832-1920)", suffixe
assert "1832" not in net and "1920" not in net, net
assert "né" not in net and "mort" not in net, net
assert net.startswith("Wilhelm Wundt est un"), net
s2, n2 = analyser_biographie(
    "Jean Dupont, né le 5 mai 1960, est un sociologue français.")
assert s2 == "(1960-)", s2
assert "1960" not in n2 and n2.startswith("Jean Dupont est un"), (s2, n2)
s3, n3 = analyser_biographie(
    "La synapse est une zone de contact entre deux neurones.")
assert s3 is None and n3 == "La synapse est une zone de contact entre deux neurones."
s4, n4 = analyser_biographie(
    "William James (1842-1910) est un psychologue américain.")
assert s4 == "(1842-1910)" and n4.startswith("William James est un"), (s4, n4)
print("OK analyse biographie : années pour le titre, dates retirées du texte")


# --- 2. parcours interactif ------------------------------------------------
class FakePage:
    def __init__(self):
        self.stack = []

    def show_dialog(self, dlg):
        self.stack.append(dlg)

    def pop_dialog(self):
        if self.stack:
            self.stack.pop()

    def update(self):
        pass


class SyncThread:
    """Exécute les threads de l'éditeur de façon synchrone pour le test."""

    def __init__(self, target=None, args=(), daemon=None, **kw):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


threading.Thread = SyncThread

DATA = {"titre": "F", "recto": [
    {"type": "table", "titre": "Définitions", "face": "recto", "numero": 1,
     "colonnes": ["Terme", "Définition"],
     "lignes": [["TermeInconnu", ""], ["TermeConnu", ""]]}], "verso": []}
sec = DATA["recto"][0]
page = FakePage()
messages = []
ed = editeur.EditeurSections(
    get_data=lambda: DATA, on_contenu=lambda: None,
    on_structure=lambda: None, page=page,
    notifier=lambda msg, erreur=False: messages.append(msg))
ed.construire()


def handler(c, name):
    return getattr(c, name, None) or c._values.get(name)


def texte_de(c):
    for cle in ("content", "text", "value"):
        v = c._values.get(cle)
        if isinstance(v, str):
            return v
        v = getattr(c, cle, None)
        if isinstance(v, str):
            return v
    return ""


def walk_all(c, predicate, out, seen=None):
    if seen is None:
        seen = set()
    if isinstance(c, ft.Control):
        if id(c) in seen:
            return out
        seen.add(id(c))
        if predicate(c):
            out.append(c)
        for cle in ("content", "controls", "title", "subtitle", "leading",
                    "trailing", "actions"):
            walk_all(getattr(c, cle, None), predicate, out, seen)
        for v in list(c._values.values()):
            if isinstance(v, (ft.Control, list, tuple)):
                walk_all(v, predicate, out, seen)
    elif isinstance(c, (list, tuple)):
        for sub in c:
            walk_all(sub, predicate, out, seen)
    return out


def clique(c, name="on_click"):
    h = handler(c, name)
    assert h is not None
    h(None)


# article exact introuvable -> suggestions
def faux_resume(titre):
    if titre == "TermeInconnu":
        raise RuntimeError("404")
    if titre == "TermeConnu":
        return ("TermeConnu", "Définition exacte du terme connu.")
    if titre == "Article proche":
        return ("Article proche",
                "Le terme est défini ici comme une notion importante pour la fiche.")
    raise RuntimeError("inconnu")


ws.resume = faux_resume
ws.rechercher_articles = lambda terme, limite=5: [
    ("Article proche", "Extrait pertinent"),
    ("Autre article", "Autre extrait")]

ed._wiki_ligne(sec, 0)
assert page.stack, "aucun dialogue de suggestions"
dlg = page.stack[-1]
assert "Pas d'article exact" in texte_de(dlg.title)
tuiles = walk_all(dlg, lambda c: isinstance(c, ft.ListTile), [])
titres = [texte_de(handler(t, "title")) for t in tuiles]
assert titres == ["Article proche", "Autre article"], titres
print("OK choix des articles les plus pertinents proposé")

# choisir « Article proche » -> alternative -> remplacement
clique(tuiles[0])
dlg_alt = page.stack[-1]
assert "Alternative Wikipédia" in texte_de(dlg_alt.title)
btn_remplacer = walk_all(
    dlg_alt.actions,
    lambda c: texte_de(c) == "Remplacer la définition", [])[0]
clique(btn_remplacer)
assert sec["lignes"][0][1].startswith("Le terme est défini ici"), sec["lignes"][0]
assert not page.stack
print("OK remplacement par l'article choisi")

# article exact trouvé -> dialogue direct, sans suggestions
ed._wiki_ligne(sec, 1)
dlg_alt = page.stack[-1]
assert "Alternative Wikipédia" in texte_de(dlg_alt.title)
btn_annuler = walk_all(dlg_alt.actions,
                       lambda c: texte_de(c) == "Annuler", [])[0]
clique(btn_annuler)
assert sec["lignes"][1][1] == ""
print("OK article exact : dialogue direct sans suggestions")
# 3. collage direct d'un lien Wikipédia dans le dialogue de suggestions
def faux_resume2(titre):
    if titre == "Article par lien":
        return ("Article par lien", "Définition depuis le lien collé.")
    if titre == "Wundt":
        return ("Wilhelm Wundt", wundt)
    return faux_resume(titre)


ws.resume = faux_resume2
sec["lignes"].append(["LienInconnu", ""])
ed._wiki_ligne(sec, 2)
dlg = page.stack[-1]
champ_lien = walk_all(dlg, lambda c: isinstance(c, ft.TextField)
                      and handler(c, "label") == "Lien Wikipédia (URL)",
                      [])[0]
btn_lien = walk_all(dlg, lambda c: texte_de(c) == "Utiliser ce lien", [])[0]
# lien invalide : message d'erreur, le dialogue reste ouvert
champ_lien._values["value"] = "https://example.com/foo"
clique(btn_lien)
assert page.stack and "valide" in messages[-1], messages
# lien valide : charge l'article et propose le remplacement
champ_lien._values["value"] = "https://fr.wikipedia.org/wiki/Article_par_lien"
clique(btn_lien)
dlg_alt = page.stack[-1]
assert "Alternative Wikipédia" in texte_de(dlg_alt.title)
btn_remplacer = walk_all(
    dlg_alt.actions,
    lambda c: texte_de(c) == "Remplacer la définition", [])[0]
clique(btn_remplacer)
assert sec["lignes"][2][1] == "Définition depuis le lien collé.", \
    sec["lignes"][2]
assert not page.stack
print("OK collage direct d'un lien Wikipédia")
# 4. biographie : années dans le titre, dates retirées du texte
sec["lignes"].append(["Wundt", ""])
ed._wiki_ligne(sec, 3)
dlg_alt = page.stack[-1]
assert "Alternative Wikipédia" in texte_de(dlg_alt.title)
btn_remplacer = walk_all(
    dlg_alt.actions,
    lambda c: texte_de(c) == "Remplacer la définition", [])[0]
clique(btn_remplacer)
assert sec["lignes"][3][0] == "Wundt (1832-1920)", sec["lignes"][3][0]
assert sec["lignes"][3][1].startswith("Wilhelm Wundt est un"), \
    sec["lignes"][3][1]
assert "1832" not in sec["lignes"][3][1] and "1920" not in sec["lignes"][3][1]
print("OK biographie : titre enrichi des années, texte nettoyé")
print("TOUS LES TESTS SUGGESTIONS SONT PASSÉS")
