# -*- coding: utf-8 -*-
"""Test headless : suppression d'une fiche depuis « Mes fiches », avec ou
sans suppression des entrées du glossaire liées. Dossier et mémoire isolés."""
import json
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-suppr-")
DOSSIER = tempfile.mkdtemp(prefix="fiches-docs-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft

# --- fiches factices -------------------------------------------------------
for nom in ("fiche_a", "fiche_b"):
    with open(os.path.join(DOSSIER, nom + ".docx"), "w") as f:
        f.write("factice")
    with open(os.path.join(DOSSIER, nom + ".json"), "w", encoding="utf-8") as f:
        json.dump({"titre": nom, "recto": [], "verso": []}, f)
# fiche_a plus récente -> première dans la liste
os.utime(os.path.join(DOSSIER, "fiche_a.docx"), (2000000000, 2000000000))

import memoire

m = memoire.charger()
m["glossaire"] = {
    "synapse": {"terme": "Synapse", "definition": "x" * 40,
                "fiches": ["fiche_a.docx", "fiche_b.docx"],
                "occurrences": 2, "ue": "Général"},
    "neurone": {"terme": "Neurone", "definition": "x" * 40,
                "fiches": ["fiche_a.json"], "occurrences": 1, "ue": "Général"},
    "anions": {"terme": "Anions", "definition": "x" * 40,
               "fiches": ["fiche_b.docx"], "occurrences": 1, "ue": "Général"},
}
m["journal"] = [{"fichier": "fiche_a.docx"}, {"fichier": "fiche_b.docx"}]
m["densites"] = [{"fichier": "fiche_a.docx"}, {"fichier": "fiche_b.docx"}]
memoire.sauvegarder(m)
assert len(memoire.entrees_liees_fiche(["fiche_a.docx", "fiche_a.json"])) == 2
print("OK comptage des entrées liées (docx + json)")


class FakePage:
    def __init__(self):
        self.services = []
        self.overlay = []
        self.controls = []
        self.stack = []
        self.snackbars = []

    def add(self, *controls):
        self.controls.extend(controls)

    def update(self):
        pass

    def show_dialog(self, dlg):
        if isinstance(dlg, ft.SnackBar):
            self.snackbars.append(dlg)
        else:
            self.stack.append(dlg)

    def pop_dialog(self):
        if self.stack:
            self.stack.pop()


from fiche_flet import app

app._dossier_fiches = lambda: DOSSIER      # ne touche pas au vrai dossier
page = FakePage()
app.main(page)



def texte_de(c):
    """Texte d'un contrôle quelle que soit la clé utilisée par Flet."""
    for cle in ("content", "text", "value"):
        v = c._values.get(cle)
        if isinstance(v, str):
            return v
        v = getattr(c, cle, None)
        if isinstance(v, str):
            return v
    return ""

def handler(c, name):
    return getattr(c, name, None) or c._values.get(name)


def walk(c, predicate):
    if isinstance(c, ft.Control):
        if predicate(c):
            return c
        r = walk(getattr(c, "content", None), predicate)
        if r is not None:
            return r
        for sub in getattr(c, "controls", None) or []:
            r = walk(sub, predicate)
            if r is not None:
                return r
    elif isinstance(c, (list, tuple)):
        for sub in c:
            r = walk(sub, predicate)
            if r is not None:
                return r
    return None


def clique(c, name="on_click"):
    h = handler(c, name)
    assert h is not None, f"handler {name} absent"
    h(None)


def titre_dialogue():
    dlg = page.stack[-1]
    return walk(dlg, lambda c: isinstance(c, ft.Text)
                and c._values.get("size", 0) >= 18) or dlg.title


# 1. ouvre « Mes fiches » via le badge du bandeau Fiche
btn = walk(page.controls, lambda c: isinstance(c, ft.Container)
           and getattr(c, "tooltip", None)
           == "Ouvrir, modifier ou supprimer une fiche")
clique(btn)
dlg = page.stack[-1]
tuiles = [c for c in dlg.content.controls if isinstance(c, ft.ListTile)]
assert len(tuiles) == 2, len(tuiles)
assert "fiche_a" in texte_de(handler(tuiles[0], "title"))
print("OK liste des fiches")

# 2. corbeille de fiche_a -> confirmation avec le choix glossaire
trailing = handler(tuiles[0], "trailing")
clique(trailing)
dlg_conf = page.stack[-1]
texte = walk(dlg_conf, lambda c: isinstance(c, ft.Text)
             and "glossaire" in texte_de(c))
assert texte is not None and "2 entrée(s)" in texte_de(texte), \
    texte_de(texte) if texte is not None else None
print("OK confirmation propose le choix glossaire (2 entrées liées)")

# 3. « Garder le glossaire » : fichiers supprimés, entrées conservées
btn_garder = walk(dlg_conf.actions, lambda c: texte_de(c)
                  == "Garder le glossaire")
clique(btn_garder)
assert not os.path.exists(os.path.join(DOSSIER, "fiche_a.docx"))
assert not os.path.exists(os.path.join(DOSSIER, "fiche_a.json"))
assert os.path.exists(os.path.join(DOSSIER, "fiche_b.docx"))
m = memoire.charger()
assert m["glossaire"]["synapse"]["fiches"] == ["fiche_b.docx"]
assert m["glossaire"]["synapse"]["occurrences"] == 1
assert "neurone" in m["glossaire"]            # conservée, détachée
assert m["glossaire"]["neurone"]["fiches"] == []
assert "anions" in m["glossaire"]             # fiche_b intacte
assert [j["fichier"] for j in m["journal"]] == ["fiche_b.docx"]
assert [d["fichier"] for d in m["densites"]] == ["fiche_b.docx"]
print("OK suppression avec glossaire conservé")

# 4. la liste s'est rafraîchie ; supprime fiche_b EN supprimant le glossaire
dlg = page.stack[-1]
tuiles = [c for c in dlg.content.controls if isinstance(c, ft.ListTile)]
assert len(tuiles) == 1
clique(handler(tuiles[0], "trailing"))
dlg_conf = page.stack[-1]
btn_suppr = walk(dlg_conf.actions, lambda c: texte_de(c)
                 == "Supprimer aussi les entrées")
clique(btn_suppr)
assert not os.path.exists(os.path.join(DOSSIER, "fiche_b.docx"))
m = memoire.charger()
assert "synapse" not in m["glossaire"]        # liée à fiche_b : supprimée
assert "anions" not in m["glossaire"]
assert "neurone" in m["glossaire"]            # liée à fiche_a : conservée
assert m["journal"] == [] and m["densites"] == []
print("OK suppression avec glossaire supprimé")
print("TOUS LES TESTS DE SUPPRESSION SONT PASSÉS")
