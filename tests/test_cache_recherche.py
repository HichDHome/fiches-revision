# -*- coding: utf-8 -*-
"""Test headless : cache persistant illimité des résultats de recherche.

Vérifie le stockage, la normalisation des clés, l'invalidation, le vidage,
et l'utilisation effective du cache par `recherche.chercher` (sans appel
réseau lorsque la requête est déjà connue).
"""
import os
import sys
import tempfile

sys.stdout.reconfigure(errors="replace")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="fiches-cache-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cache_recherche as cc
import recherche

# --- 1. stockage / récupération des recherches ---------------------------
res = {"wikipedia_fr": [{"titre": "Mémoire", "texte": "La mémoire…"}]}
cc.set_recherche("Mémoire", ["wikipedia_fr"], res)
assert cc.get_recherche("Mémoire", ["wikipedia_fr"]) == res
# normalisation : casse et accents ne changent pas la clé
assert cc.get_recherche("memoire", ["wikipedia_fr"]) == res
assert cc.get_recherche("  MÉMOIRE  ", ["wikipedia_fr"]) == res
# sources différentes -> clé différente
assert cc.get_recherche("Mémoire", ["wikipedia_en"]) is None
assert cc.get_recherche("Mémoire", None) is None
print("OK stockage + normalisation des recherches")

# --- 2. résumés et suggestions -------------------------------------------
cc.set_resume("Sigmund Freud", ("Sigmund Freud", "Neurologue autrichien…"))
assert cc.get_resume("sigmund freud") == ("Sigmund Freud",
                                          "Neurologue autrichien…")
assert cc.get_resume("inconnu") is None
cc.set_articles("dopamine", 5, [("Dopamine", "Neurotransmetteur…")])
assert cc.get_articles("Dopamine", 5) == [["Dopamine", "Neurotransmetteur…"]]
assert cc.get_articles("Dopamine", 3) is None       # limite fait partie de la clé
print("OK résumés + suggestions en cache")

# --- 3. stats / invalidation / vidage ------------------------------------
s = cc.stats()
assert s["recherches"] == 1 and s["resumes"] == 1 and s["articles"] == 1, s
cc.invalider("Mémoire", ["wikipedia_fr"])
assert cc.get_recherche("Mémoire", ["wikipedia_fr"]) is None
assert cc.get_resume("Sigmund Freud") is not None   # les résumés sont conservés
cc.vider()
assert cc.stats() == {"recherches": 0, "resumes": 0, "articles": 0}
print("OK stats + invalidation ciblée + vidage complet")

# --- 4. recherche.chercher utilise le cache (pas d'appel réseau) ----------
appels = {"n": 0}


def faux_connector(req, cfg):
    appels["n"] += 1
    return [{"titre": f"Résultat {appels['n']}", "texte": "texte"}]


recherche.CONNECTEURS["wikipedia"] = faux_connector
recherche.charger_sources = lambda: {"sources": {
    "wikipedia_fr": {"type": "wikipedia", "actif": True, "lang": "fr"}}}

premier = recherche.chercher("Permanence de l'objet", ["wikipedia_fr"])
assert appels["n"] == 1, appels
second = recherche.chercher("Permanence de l'objet", ["wikipedia_fr"])
assert appels["n"] == 1, f"le cache aurait dû éviter l'appel : {appels}"
assert second == premier
# rafraîchissement forcé : nouvel appel réseau et nouveau cache
troisieme = recherche.chercher_sans_cache("Permanence de l'objet",
                                          ["wikipedia_fr"])
assert appels["n"] == 2, appels
assert troisieme != premier
quatrieme = recherche.chercher("Permanence de l'objet", ["wikipedia_fr"])
assert appels["n"] == 2 and quatrieme == troisieme
print("OK chercher() sert le cache, --rafraichir renouvelle")

print("TOUS LES TESTS CACHE SONT PASSÉS")
