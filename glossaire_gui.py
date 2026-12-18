# -*- coding: utf-8 -*-
"""Glossaire de Fiches-Revision : fenêtre de consultation triée par lettre.

Usage :
    python glossaire_gui.py            # ouvre la fenêtre
    (aussi lancé par le skin Rainmeter : clic sur la carte « Glossaire appris »)

Navigation :
    - arbre trié par lettre initiale (A, B, C… #),
    - filtre de recherche instantané,
    - détail au clic (UE, type, occurrences, définition complète),
    - édition de la définition et suppression (contrôle qualité).
"""

import os
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memoire

LARGEUR = 780
HAUTEUR = 520


def _sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))


def _cle_tri(terme):
    """Clé de tri alphabétique insensible aux accents et à la casse."""
    return _sans_accents(terme.casefold()).lstrip("'\"« “- ")


def _lettre(terme):
    c = _cle_tri(terme)[:1].upper()
    return c if ("A" <= c <= "Z") else "#"


def _entrees():
    """Toutes les entrées (glossaire + auteurs) sous forme normalisée."""
    m = memoire.charger()
    lignes = []
    for e in m.get("glossaire", {}).values():
        lignes.append({
            "cle": e["terme"].lower(), "terme": e["terme"],
            "ue": e.get("ue", "Général"), "type": e.get("type", "definition"),
            "occ": e.get("occurrences", 1),
            "maj": e.get("maj", ""), "source": e.get("source", ""),
            "definition": e.get("definition", ""),
            "type_entree": "definition",
        })
    for e in m.get("auteurs", {}).values():
        lignes.append({
            "cle": e["nom"].lower(), "terme": e["nom"],
            "ue": e.get("ue", "Général"), "type": "auteur",
            "occ": "", "maj": e.get("maj", ""), "source": e.get("source", ""),
            "definition": e.get("contribution", ""),
            "type_entree": "auteur",
        })
    lignes.sort(key=lambda x: _cle_tri(x["terme"]))
    return lignes


class GlossaireFrame(ttk.Frame):
    """Composant réutilisable : arbre par lettre + filtre + détail.

    Embarqué dans l'onglet Mémoire de interface.py et dans la fenêtre
    autonome ci-dessous (lancée aussi depuis le skin Rainmeter).
    """

    def __init__(self, parent):
        super().__init__(parent, padding=4)
        self.entrees = []
        self.selection = None
        self._construire()
        self._recharger()

    # ------------------------------------------------------------ interface
    def _construire(self):
        haut = ttk.Frame(self, padding=(8, 8, 8, 4))
        haut.pack(fill="x")
        ttk.Label(haut, text="Filtre :").pack(side="left")
        self.filtre_var = tk.StringVar()
        champ = ttk.Entry(haut, textvariable=self.filtre_var, width=30)
        champ.pack(side="left", padx=4)
        champ.bind("<KeyRelease>", lambda e: self._remplir_arbre())
        self.lbl_total = ttk.Label(haut, text="")
        self.lbl_total.pack(side="left", padx=8)

        milieu = ttk.Frame(self, padding=(8, 0, 8, 0))
        milieu.pack(fill="both", expand=True)

        # --- arbre gauche
        cadre_arbre = ttk.LabelFrame(milieu, text="Termes (par lettre)",
                                     padding=4)
        cadre_arbre.pack(side="left", fill="both", expand=True)
        self.arbre = ttk.Treeview(cadre_arbre, columns=("ue", "type"),
                                  selectmode="browse")
        self.arbre.heading("#0", text="Terme")
        self.arbre.heading("ue", text="UE")
        self.arbre.heading("type", text="Type")
        self.arbre.column("#0", width=230, stretch=True)
        self.arbre.column("ue", width=150, stretch=True)
        self.arbre.column("type", width=80, anchor="center")
        scroll = ttk.Scrollbar(cadre_arbre, command=self.arbre.yview)
        self.arbre.configure(yscrollcommand=scroll.set)
        self.arbre.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.arbre.bind("<<TreeviewSelect>>", self._voir_detail)
        self.arbre.tag_configure("lettre", font=("Segoe UI Semibold", 10))

        # --- détail droite
        detail = ttk.LabelFrame(milieu, text="Détail", padding=6)
        detail.pack(side="left", fill="both", padx=(8, 0), pady=(0, 0),
                    ipadx=2)
        detail.pack_propagate(False)
        detail.configure(width=300)

        self.lbl_terme = ttk.Label(detail, text="", wraplength=270,
                                   font=("Segoe UI Semibold", 11))
        self.lbl_terme.pack(anchor="w")
        self.lbl_infos = ttk.Label(detail, text="", wraplength=270,
                                   foreground="#5a6478")
        self.lbl_infos.pack(anchor="w", pady=(2, 6))
        self.txt_def = tk.Text(detail, wrap="word", height=12, relief="flat",
                               background="#f4f6fa", padx=8, pady=6,
                               font=("Segoe UI", 9))
        self.txt_def.pack(fill="both", expand=True)
        self.txt_def.configure(state="disabled")

        bas = ttk.Frame(detail, padding=(0, 6, 0, 0))
        bas.pack(fill="x")
        ttk.Button(bas, text="Modifier la définition",
                   command=self._modifier).pack(side="left")
        ttk.Button(bas, text="Supprimer", command=self._supprimer
                   ).pack(side="left", padx=4)
        self.lbl_statut = ttk.Label(self, text="", padding=(8, 2),
                                    foreground="#2a7a3b")
        self.lbl_statut.pack(fill="x")
        self.selection = None

    # ------------------------------------------------------------- données
    def _recharger(self):
        self.entrees = _entrees()
        total = len(self.entrees)
        ues = len({e["ue"] for e in self.entrees})
        self.lbl_total.configure(text=f"{total} entrées · {ues} UE")
        self._remplir_arbre()

    def _remplir_arbre(self):
        filtre = _sans_accents(self.filtre_var.get().strip().lower())
        self.arbre.delete(*self.arbre.get_children())
        lettres = {}
        for e in self.entrees:
            if filtre and filtre not in _sans_accents(
                    e["terme"].lower()) \
                    and filtre not in _sans_accents(e["definition"].lower()):
                continue
            lettres.setdefault(_lettre(e["terme"]), []).append(e)
        for lettre in sorted(lettres, key=lambda x: (x == "#", x)):
            parent = self.arbre.insert("", "end", text=lettre, open=True,
                                       tags=("lettre",))
            for e in lettres[lettre]:
                type_aff = "définition" if e["type"] == "definition" \
                    else e["type"]
                self.arbre.insert(parent, "end", text=e["terme"],
                                  values=(e["ue"], type_aff),
                                  tags=("entree",))

    def _entree_selectionnee(self):
        sel = self.arbre.selection()
        if not sel:
            return None
        item = self.arbre.item(sel[0])
        if not item["values"]:          # ligne « lettre » du groupe
            return None
        texte = item["text"]
        return next((e for e in self.entrees
                     if e["terme"] == texte), None)

    def _voir_detail(self, _evt=None):
        e = self._entree_selectionnee()
        self.selection = e
        if not e:
            return
        self.lbl_terme.configure(text=e["terme"])
        infos = f"UE : {e['ue']} · type : {e['type']}"
        if e["occ"] != "":
            infos += f" · vu {e['occ']} fois"
        if e["maj"]:
            infos += f" · maj {e['maj']}"
        if e["source"]:
            infos += f" · source : {e['source']}"
        self.lbl_infos.configure(text=infos)
        self.txt_def.configure(state="normal")
        self.txt_def.delete("1.0", "end")
        self.txt_def.insert("1.0", e["definition"] or "(définition vide)")
        self.txt_def.configure(state="disabled")

    # ------------------------------------------------------------- actions
    def _modifier(self):
        e = self.selection
        if not e:
            return
        boite = tk.Toplevel(self)
        boite.title(f"Modifier — {e['terme']}")
        boite.geometry("420x300")
        boite.transient(self)
        ttk.Label(boite, text="Terme :").pack(anchor="w", padx=10, pady=(10, 0))
        ttk.Label(boite, text=e["terme"], font=("Segoe UI Semibold", 10)
                  ).pack(anchor="w", padx=10)
        ttk.Label(boite, text="Définition :").pack(anchor="w", padx=10,
                                                   pady=(8, 0))
        txt = tk.Text(boite, wrap="word", height=9, padx=6, pady=4)
        txt.pack(fill="both", expand=True, padx=10)
        txt.insert("1.0", e["definition"])

        def enregistrer():
            nouvelle = txt.get("1.0", "end").strip()
            if not nouvelle:
                self.lbl_statut.configure(text="Définition vide : abandon.",
                                          foreground="#a33")
                return
            retour, message = memoire.injecter_ressource(
                e["ue"], e["type"], e["terme"], nouvelle)
            boite.destroy()
            self.lbl_statut.configure(text=message)
            self._recharger()

        barre = ttk.Frame(boite, padding=8)
        barre.pack(fill="x")
        ttk.Button(barre, text="Enregistrer", command=enregistrer
                   ).pack(side="right")
        ttk.Button(barre, text="Annuler", command=boite.destroy
                   ).pack(side="right", padx=4)

    def _supprimer(self):
        e = self.selection
        if not e:
            return
        if not tk.messagebox.askyesno(
                "Supprimer",
                f"Supprimer « {e['terme']} » du glossaire ?"):
            return
        if memoire.supprimer_entree(e["cle"], e["type_entree"]):
            self.lbl_statut.configure(text=f"« {e['terme']} » supprimé.")
            self.selection = None
            self._recharger()
        else:
            self.lbl_statut.configure(text="Suppression impossible.",
                                      foreground="#a33")


class Glossaire(tk.Tk):
    """Fenêtre autonome (lancée aussi depuis le skin Rainmeter)."""

    def __init__(self):
        super().__init__()
        try:
            import icones
            self.title(icones.titre_fenetre("Glossaire"))
            icones.appliquer(self)
        except Exception:
            self.title("Fiches-Révision — Glossaire")
        self.geometry(f"{LARGEUR}x{HAUTEUR}")
        self.minsize(640, 420)
        GlossaireFrame(self).pack(fill="both", expand=True)


def main():
    app = Glossaire()
    app.mainloop()


if __name__ == "__main__":
    main()
