# -*- coding: utf-8 -*-
"""
Interface graphique de Psychodata — fiches de révision A5 recto/verso.

Onglets :
    1. Fiche        : charger/éditer le JSON, générer le .docx
    2. Cours (PDF)  : extraire le texte d'un PDF de cours
    3. Psychodata   : rechercher dans les sources ouvertes
    4. Mémoire      : ce que le système a appris (glossaire, stats)
    5. Éditeur UE   : classer par UE, injecter définitions/concepts/auteurs,
                      options des dossiers

Lancement :
    python interface.py
"""

import json
import os
import sys
import threading
import traceback
import webbrowser

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

DOSSIER = os.path.dirname(os.path.abspath(__file__))
os.chdir(DOSSIER)

MODELE_JSON = """{
  "titre": "CM N°X — Intitulé du cours",
  "sous_titre": "Sous-titre / thème",
  "ue": "Général",
  "meta": {
    "Matière": "...",
    "N° CM / Séance": "...",
    "Thème abordé": "..."
  },
  "recto": [
    {
      "type": "liste",
      "numero": 1,
      "titre": "Concepts et notions clés",
      "sous_titre": "les idées centrales du cours",
      "items": ["Point clé 1.", {"terme": "Terme", "detail": "précision"}]
    },
    {
      "type": "table",
      "numero": 2,
      "titre": "Définitions",
      "sous_titre": "à retenir telles quelles",
      "colonnes": ["Terme", "Définition / repère"],
      "lignes": [["Terme", "Sa définition"]]
    }
  ],
  "verso": [
    {
      "type": "table",
      "numero": 3,
      "titre": "Schéma — étapes",
      "sous_titre": "...",
      "colonnes": ["Étape", "Contenu"],
      "lignes": [["1. ...", "..."]]
    },
    {
      "type": "attention",
      "texte": "Deux fils rouges du chapitre..."
    }
  ]
}
"""


def lancer_dans_thread(fn, apres=None):
    """Exécute fn en arrière-plan, puis apres(resultat) dans l'interface."""
    def travail():
        try:
            res = fn()
            erreur = None
        except Exception as e:            # noqa
            res = None
            erreur = "".join(traceback.format_exc())
        if apres:
            racine.after(0, lambda: apres(res, erreur))
    t = threading.Thread(target=travail, daemon=True)
    t.start()


# ----------------------------------------------------------------------------
# Application
# ----------------------------------------------------------------------------
class PsychodataApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Psychodata — fiches de révision A5")
        self.geometry("980x680")
        self.minsize(860, 600)

        self.chemin_json = None
        self._construire_ui()

    # ------------------------------------------------------------------ UI
    def _construire_ui(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        self._onglet_fiche()
        self._onglet_pdf()
        self._onglet_psychodata()
        self._onglet_memoire()
        self._onglet_editeur()

        self.statut = tk.StringVar(value="Prêt.")
        barre = ttk.Label(self, textvariable=self.statut, relief="sunken",
                          anchor="w", padding=(6, 3))
        barre.pack(fill="x", side="bottom")

    def _zone_texte(self, parent, hauteur=18):
        zone = scrolledtext.ScrolledText(parent, wrap="word", height=hauteur,
                                         font=("Consolas", 10))
        zone.pack(fill="both", expand=True)
        return zone

    # ------------------------------------------------------------- Onglet 1
    def _onglet_fiche(self):
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  Fiche  ")

        haut = ttk.Frame(onglet)
        haut.pack(fill="x")
        ttk.Button(haut, text="Charger un JSON…",
                   command=self._charger_json).pack(side="left")
        ttk.Button(haut, text="Enregistrer le JSON",
                   command=self._sauver_json).pack(side="left", padx=4)
        ttk.Button(haut, text="Nouveau (modèle)",
                   command=self._nouveau_modele).pack(side="left")

        ttk.Label(onglet, text="Contenu de la fiche (JSON, éditable) :"
                  ).pack(anchor="w", pady=(8, 2))
        self.json_zone = self._zone_texte(onglet)
        self.json_zone.insert("1.0", MODELE_JSON)

        bas = ttk.Frame(onglet)
        bas.pack(fill="x", pady=8)
        ttk.Label(bas, text="Police :").pack(side="left")
        self.police_var = tk.StringVar(value="(auto — suggérée par la mémoire)")
        ttk.Combobox(bas, textvariable=self.police_var, width=30,
                     values=["(auto — suggérée par la mémoire)",
                             "6.0", "6.5", "7.0", "7.5"],
                     state="readonly").pack(side="left", padx=4)
        self.btn_generer = ttk.Button(bas, text="Générer la fiche .docx",
                                      command=self._generer)
        self.btn_generer.pack(side="left", padx=8)
        ttk.Button(bas, text="Ouvrir le dossier de sortie",
                   command=lambda: os.startfile(
                       parametres.dossier_fiches())).pack(side="left")

        self.journal_fiche = tk.StringVar(value="")
        ttk.Label(onglet, textvariable=self.journal_fiche, foreground="#555"
                  ).pack(anchor="w")

    # ------------------------------------------------------------- Onglet 2
    def _onglet_pdf(self):
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  Cours (PDF)  ")

        haut = ttk.Frame(onglet)
        haut.pack(fill="x")
        ttk.Button(haut, text="Choisir un PDF de cours…",
                   command=self._choisir_pdf).pack(side="left")
        self.chemin_pdf = tk.StringVar(value="")
        ttk.Label(haut, textvariable=self.chemin_pdf, foreground="#555"
                  ).pack(side="left", padx=8)

        ttk.Label(onglet, text="Texte extrait :"
                  ).pack(anchor="w", pady=(8, 2))
        self.pdf_zone = self._zone_texte(onglet)

        bas = ttk.Frame(onglet)
        bas.pack(fill="x", pady=8)
        ttk.Button(bas, text="Enregistrer le texte (.txt)",
                   command=self._sauver_texte).pack(side="left")

    # ------------------------------------------------------------- Onglet 3
    def _onglet_psychodata(self):
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  Psychodata  ")

        haut = ttk.Frame(onglet)
        haut.pack(fill="x")
        ttk.Label(haut, text="Recherche :").pack(side="left")
        self.requete_var = tk.StringVar()
        champ = ttk.Entry(haut, textvariable=self.requete_var, width=42)
        champ.pack(side="left", padx=6)
        champ.bind("<Return>", lambda e: self._rechercher())
        self.btn_recherche = ttk.Button(haut, text="Rechercher",
                                        command=self._rechercher)
        self.btn_recherche.pack(side="left")

        ligne_sources = ttk.Frame(onglet)
        ligne_sources.pack(fill="x", pady=4)
        ttk.Label(ligne_sources, text="Sources :").pack(side="left")
        self.cases_sources = {}
        try:
            with open("sources.json", encoding="utf-8") as f:
                reg = json.load(f)
            for nom, cfg in reg["sources"].items():
                var = tk.BooleanVar(value=cfg.get("actif", True))
                cb = ttk.Checkbutton(ligne_sources, text=nom, variable=var)
                cb.pack(side="left", padx=4)
                self.cases_sources[nom] = var
        except Exception:
            ttk.Label(ligne_sources, text="(sources.json introuvable)"
                      ).pack(side="left")

        self.psy_zone = self._zone_texte(onglet)

    # ------------------------------------------------------------- Onglet 4
    def _onglet_memoire(self):
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  Mémoire  ")

        haut = ttk.Frame(onglet)
        haut.pack(fill="x")
        ttk.Button(haut, text="Rafraîchir", command=self._afficher_memoire
                   ).pack(side="left")
        ttk.Label(haut, text="Terme :").pack(side="left", padx=(14, 2))
        self.terme_var = tk.StringVar()
        champ = ttk.Entry(haut, textvariable=self.terme_var, width=28)
        champ.pack(side="left")
        champ.bind("<Return>", lambda e: self._voir_terme())
        ttk.Button(haut, text="Voir", command=self._voir_terme).pack(side="left")

        self.memoire_zone = self._zone_texte(onglet)
        self._afficher_memoire()

    # ------------------------------------------------------------- Onglet 5
    def _onglet_editeur(self):
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  Éditeur UE  ")

        # ---- ligne 1 : gestion des UE
        ligne_ue = ttk.LabelFrame(onglet, text="Unités d'enseignement (UE)",
                                  padding=6)
        ligne_ue.pack(fill="x")
        ttk.Label(ligne_ue, text="UE :").pack(side="left")
        self.ue_var = tk.StringVar()
        self.ue_combo = ttk.Combobox(ligne_ue, textvariable=self.ue_var,
                                     width=24, state="readonly",
                                     postcommand=self._maj_ues)
        self.ue_combo.pack(side="left", padx=4)
        self.ue_combo.bind("<<ComboboxSelected>>",
                           lambda e: self._afficher_ue())
        self.nouvelle_ue_var = tk.StringVar()
        champ_ue = ttk.Entry(ligne_ue, textvariable=self.nouvelle_ue_var,
                             width=20)
        champ_ue.pack(side="left", padx=(12, 2))
        champ_ue.bind("<Return>", lambda e: self._ajouter_ue())
        ttk.Button(ligne_ue, text="+ Créer",
                   command=self._ajouter_ue).pack(side="left")
        ttk.Button(ligne_ue, text="Supprimer l'UE",
                   command=self._supprimer_ue).pack(side="left", padx=4)

        # ---- ligne 2 : tableau des entrées de l'UE
        cadre_table = ttk.LabelFrame(
            onglet, text="Entrées de l'UE (définitions, concepts, auteurs)",
            padding=6)
        cadre_table.pack(fill="both", expand=True, pady=(6, 0))
        colonnes = ("type", "terme", "apercu", "occ", "source")
        self.arbre = ttk.Treeview(cadre_table, columns=colonnes, show="headings",
                                  height=8)
        for col, titre, largeur in (
                ("type", "Type", 90), ("terme", "Terme / Auteur", 180),
                ("apercu", "Définition / contribution", 380),
                ("occ", "Vu", 40), ("source", "Origine", 80)):
            self.arbre.heading(col, text=titre)
            self.arbre.column(col, width=largeur, anchor="w" if col != "occ"
                              else "center", stretch=(col == "apercu"))
        self.arbre.pack(side="left", fill="both", expand=True)
        asc = ttk.Scrollbar(cadre_table, orient="vertical",
                            command=self.arbre.yview)
        self.arbre.configure(yscrollcommand=asc.set)
        asc.pack(side="left", fill="y")

        barre_table = ttk.Frame(cadre_table)
        barre_table.pack(side="left", fill="y", padx=(6, 0))
        ttk.Label(barre_table, text="Reclasser vers :").pack(anchor="w")
        self.reclasse_ue_var = tk.StringVar()
        self.reclasse_combo = ttk.Combobox(
            barre_table, textvariable=self.reclasse_ue_var, width=18,
            state="readonly", postcommand=self._maj_ues)
        self.reclasse_combo.pack(fill="x", pady=2)
        ttk.Label(barre_table, text="Type :").pack(anchor="w")
        self.reclasse_type = tk.StringVar(value="definition")
        ttk.Combobox(barre_table, textvariable=self.reclasse_type, width=18,
                     state="readonly",
                     values=["definition", "concept", "auteur"]).pack(fill="x")
        ttk.Button(barre_table, text="Reclasser",
                   command=self._reclasser).pack(fill="x", pady=2)
        ttk.Button(barre_table, text="Supprimer l'entrée",
                   command=self._supprimer_entree).pack(fill="x", pady=2)

        # ---- ligne 3 : injection de ressources
        cadre_inj = ttk.LabelFrame(
            onglet, text="Injecter une ressource (définition, concept, auteur)",
            padding=6)
        cadre_inj.pack(fill="x", pady=6)
        ligne_inj1 = ttk.Frame(cadre_inj)
        ligne_inj1.pack(fill="x")
        ttk.Label(ligne_inj1, text="Type :").pack(side="left")
        self.inj_type = tk.StringVar(value="definition")
        ttk.Combobox(ligne_inj1, textvariable=self.inj_type, width=12,
                     state="readonly",
                     values=["definition", "concept", "auteur"]
                     ).pack(side="left", padx=(2, 10))
        ttk.Label(ligne_inj1, text="UE :").pack(side="left")
        self.inj_ue_var = tk.StringVar()
        self.inj_ue_combo = ttk.Combobox(ligne_inj1,
                                         textvariable=self.inj_ue_var,
                                         width=24, state="readonly",
                                         postcommand=self._maj_ues)
        self.inj_ue_combo.pack(side="left", padx=4)
        ttk.Label(ligne_inj1, text="Terme / Auteur :").pack(
            side="left", padx=(10, 2))
        self.inj_terme_var = tk.StringVar()
        ttk.Entry(ligne_inj1, textvariable=self.inj_terme_var, width=30
                  ).pack(side="left")
        ttk.Label(cadre_inj, text="Définition / contribution :"
                  ).pack(anchor="w", pady=(4, 0))
        self.inj_def_zone = tk.Text(cadre_inj, height=2, wrap="word",
                                    font=("Segoe UI", 9))
        self.inj_def_zone.pack(fill="x")
        bas_inj = ttk.Frame(cadre_inj)
        bas_inj.pack(fill="x", pady=4)
        ttk.Button(bas_inj, text="Injecter dans la mémoire",
                   command=self._injecter).pack(side="left")
        ttk.Button(bas_inj, text="Rechercher dans les sources ouvertes",
                   command=self._injecter_depuis_source).pack(
            side="left", padx=6)
        ttk.Label(bas_inj, foreground="#555",
                  text="Astuce : la recherche Wikipedia (onglet Psychodata) "
                       "peut alimenter ce formulaire.").pack(side="left")

        # ---- ligne 4 : options des dossiers
        cadre_opt = ttk.LabelFrame(onglet, text="Options — dossiers",
                                   padding=6)
        cadre_opt.pack(fill="x")
        self.dossier_fiches_var = tk.StringVar()
        self.dossier_cours_var = tk.StringVar()
        for ligne, (libelle, variable, cmd) in enumerate((
                ("Dossier des fiches (JSON + .docx) :",
                 self.dossier_fiches_var, self._choisir_dossier_fiches),
                ("Dossier des cours extraits (.txt) :",
                 self.dossier_cours_var, self._choisir_dossier_cours))):
            r = ttk.Frame(cadre_opt)
            r.pack(fill="x", pady=2)
            ttk.Label(r, text=libelle, width=38).pack(side="left")
            ttk.Entry(r, textvariable=variable).pack(
                side="left", fill="x", expand=True, padx=4)
            ttk.Button(r, text="Parcourir…", command=cmd).pack(side="left")
            ttk.Button(r, text="Ouvrir", command=lambda v=variable:
                       self._ouvrir_dossier(v)).pack(side="left", padx=2)
        ttk.Button(cadre_opt, text="Enregistrer les options",
                   command=self._sauver_options).pack(anchor="w", pady=4)

        self._maj_ues()
        self._afficher_ue()
        self._charger_options()

    def _maj_ues(self):
        try:
            import parametres
            ues = parametres.ues()
        except Exception:
            ues = ["Général"]
        for combo, var in ((self.ue_combo, self.ue_var),
                           (self.reclasse_combo, self.reclasse_ue_var),
                           (self.inj_ue_combo, self.inj_ue_var)):
            courant = var.get()
            combo["values"] = ues
            if courant not in ues:
                var.set(ues[0] if ues else "")

    def _afficher_ue(self):
        import memoire
        ue = self.ue_var.get()
        for i in self.arbre.get_children():
            self.arbre.delete(i)
        donnees = memoire.par_ue().get(ue, {})
        total = 0
        for type_cle, libelle in (("definitions", "définition"),
                                  ("concepts", "concept"),
                                  ("auteurs", "auteur")):
            for e in donnees.get(type_cle, []):
                apercu = e.get("definition") or e.get("contribution") or ""
                self.arbre.insert("", "end", values=(
                    libelle, e.get("terme") or e.get("nom") or "?",
                    apercu[:110], e.get("occurrences", "—"),
                    e.get("source", "fiche")))
                total += 1
        if hasattr(self, "statut"):
            self.statut.set(f"UE « {ue} » : {total} entrée(s).")

    def _ajouter_ue(self):
        import parametres
        nom = self.nouvelle_ue_var.get().strip()
        if not nom:
            return
        parametres.ajouter_ue(nom)
        self.nouvelle_ue_var.set("")
        self._maj_ues()
        self.ue_var.set(nom)
        self._afficher_ue()
        self.statut.set(f"UE créée : {nom}")

    def _supprimer_ue(self):
        import parametres
        nom = self.ue_var.get()
        if messagebox.askyesno(
                "Supprimer l'UE",
                f"Retirer « {nom} » de la liste ?\n\nLes entrées déjà "
                "classées resteront en mémoire et pourront être reclassées "
                "vers une autre UE."):
            if parametres.supprimer_ue(nom):
                self._maj_ues()
                self._afficher_ue()
                self.statut.set(f"UE retirée de la liste : {nom}")

    def _selection_entree(self):
        sel = self.arbre.selection()
        if not sel:
            messagebox.showinfo("Aucune sélection",
                                "Sélectionne d'abord une entrée du tableau.")
            return None
        vals = self.arbre.item(sel[0], "values")
        return {"type": str(vals[0]), "terme": str(vals[1]),
                "apercu": str(vals[2])}

    def _reclasser(self):
        import memoire
        e = self._selection_entree()
        if not e:
            return
        type_map = {"définition": "definition", "concept": "concept",
                    "auteur": "auteur"}
        type_entree = type_map.get(e["type"], "definition")
        if memoire.definir_ue(e["terme"], self.reclasse_ue_var.get(),
                              type_entree):
            self._afficher_ue()
            self.statut.set(f"« {e['terme']} » → UE "
                            f"{self.reclasse_ue_var.get()}")

    def _supprimer_entree(self):
        import memoire
        e = self._selection_entree()
        if not e:
            return
        type_map = {"définition": "definition", "concept": "concept",
                    "auteur": "auteur"}
        if messagebox.askyesno("Supprimer",
                               f"Supprimer « {e['terme']} » de la mémoire ?"):
            if memoire.supprimer_entree(e["terme"],
                                        type_map.get(e["type"],
                                                     "definition")):
                self._afficher_ue()

    def _injecter(self):
        import memoire
        definition = self.inj_def_zone.get("1.0", "end").strip()
        retour, msg = memoire.injecter_ressource(
            self.inj_ue_var.get(), self.inj_type.get(),
            self.inj_terme_var.get(), definition)
        if retour == "invalide":
            messagebox.showwarning("Injection impossible", msg)
            return
        self.statut.set(msg)
        if retour == "nouveau":
            self.inj_terme_var.set("")
            self.inj_def_zone.delete("1.0", "end")
        self._afficher_ue()

    def _injecter_depuis_source(self):
        """Recherche la source ouverte pour préremplir le formulaire."""
        terme = self.inj_terme_var.get().strip()
        if not terme:
            messagebox.showinfo("Terme vide",
                                "Saisis d'abord le terme à rechercher.")
            return
        self.statut.set(f"Recherche « {terme} » pour injection…")

        def apres(res, erreur):
            if erreur:
                messagebox.showerror("Erreur de recherche", erreur)
                return
            resume = (res or "").strip()
            if resume:
                self.inj_def_zone.delete("1.0", "end")
                self.inj_def_zone.insert("1.0", resume[:600])
                self.statut.set(f"Résumé trouvé pour « {terme} » — "
                                "vérifie puis Injecter.")

        def travail():
            import psychodata
            return psychodata.resume(terme)

        lancer_dans_thread(travail, apres)

    def _charger_options(self):
        import parametres
        p = parametres.charger()
        self.dossier_fiches_var.set(p["dossier_fiches"])
        self.dossier_cours_var.set(p["dossier_cours"])

    def _sauver_options(self):
        import parametres
        p = parametres.charger()
        p["dossier_fiches"] = self.dossier_fiches_var.get().strip() or \
            p["dossier_fiches"]
        p["dossier_cours"] = self.dossier_cours_var.get().strip() or \
            p["dossier_cours"]
        parametres.sauvegarder(p)
        self.statut.set("Options enregistrées : "
                        f"{parametres.FICHIER_PARAMETRES}")

    def _choisir_dossier_fiches(self):
        d = filedialog.askdirectory(title="Dossier des fiches (JSON + .docx)")
        if d:
            self.dossier_fiches_var.set(d)

    def _choisir_dossier_cours(self):
        d = filedialog.askdirectory(title="Dossier des cours extraits (.txt)")
        if d:
            self.dossier_cours_var.set(d)

    def _ouvrir_dossier(self, variable):
        d = variable.get().strip()
        if d and os.path.isdir(d):
            os.startfile(d)

    # ---------------------------------------------------------- Actions 1
    def _charger_json(self):
        chemin = filedialog.askopenfilename(
            title="Choisir un JSON de fiche",
            filetypes=[("Fiches JSON", "*.json"), ("Tous", "*.*")])
        if not chemin:
            return
        with open(chemin, encoding="utf-8") as f:
            self.json_zone.delete("1.0", "end")
            self.json_zone.insert("1.0", f.read())
        self.chemin_json = chemin
        self.statut.set(f"Fiche chargée : {os.path.basename(chemin)}")

    def _sauver_json(self):
        try:
            import parametres
            dossier = parametres.dossier_fiches()
        except Exception:
            dossier = DOSSIER
        chemin = self.chemin_json or filedialog.asksaveasfilename(
            defaultextension=".json", initialfile="ma_fiche.json",
            initialdir=dossier,
            filetypes=[("Fiches JSON", "*.json")])
        if not chemin:
            return
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(self.json_zone.get("1.0", "end"))
        self.chemin_json = chemin
        self.statut.set(f"JSON enregistré : {chemin}")

    def _nouveau_modele(self):
        self.json_zone.delete("1.0", "end")
        self.json_zone.insert("1.0", MODELE_JSON)
        self.chemin_json = None
        self.statut.set("Nouvelle fiche (modèle vierge).")

    def _generer(self):
        try:
            data = json.loads(self.json_zone.get("1.0", "end"))
        except json.JSONDecodeError as e:
            messagebox.showerror("JSON invalide", f"Le JSON a une erreur :\n{e}")
            return
        police = self.police_var.get()
        police = None if police.startswith("(auto") else float(police)

        def apres(res, erreur):
            self.btn_generer.config(state="normal")
            if erreur:
                messagebox.showerror("Erreur de génération", erreur)
                self.statut.set("Échec de la génération.")
                return
            sortie, messages = res
            self.journal_fiche.set(messages)
            self.statut.set(f"Fiche générée : {sortie}")
            if messagebox.askyesno("Fiche générée",
                                   f"Fiche générée :\n{sortie}\n\n"
                                   "L'ouvrir avec Word ?"):
                os.startfile(sortie)

        self.btn_generer.config(state="disabled")
        self.statut.set("Génération en cours…")
        lancer_dans_thread(lambda: self._generer_travail(data, police), apres)

    def _generer_travail(self, data, police):
        import generateur_docx
        try:
            import parametres
            dossier = parametres.dossier_fiches()
        except Exception:
            dossier = DOSSIER
        base = os.path.basename((self.chemin_json or "ma_fiche")
                                .rsplit(".", 1)[0])
        sortie = os.path.join(dossier, base + ".docx")
        # capter les messages de la mémoire (suggestion, termes appris)
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            generateur_docx.generate(data, sortie, police)
        return sortie, buf.getvalue().strip()

    # ---------------------------------------------------------- Actions 2
    def _choisir_pdf(self):
        chemin = filedialog.askopenfilename(
            title="Choisir un PDF de cours", filetypes=[("PDF", "*.pdf")])
        if not chemin:
            return
        self.chemin_pdf.set(chemin)
        self.statut.set("Extraction du texte…")

        def apres(res, erreur):
            if erreur:
                messagebox.showerror("Erreur d'extraction", erreur)
                self.statut.set("Échec de l'extraction.")
                return
            self.pdf_zone.delete("1.0", "end")
            self.pdf_zone.insert("1.0", res)
            self.statut.set(f"Texte extrait ({len(res)} caractères) : "
                            f"{os.path.basename(chemin)}")

        lancer_dans_thread(lambda: self._extraire_travail(chemin), apres)

    def _extraire_travail(self, chemin):
        # PyMuPDF d'abord : rapide et robuste (pypdf peut rester bloqué
        # indéfiniment sur certains PDF mal formés) ; pypdf en repli.
        try:
            import pymupdf
            with pymupdf.open(chemin) as doc:
                if doc.needs_pass:
                    doc.authenticate("")   # PDF « protégé » sans mot de passe
                pages = [p.get_text("text") or "" for p in doc]
        except ImportError:
            from pypdf import PdfReader
            pages = [p.extract_text() or "" for p in PdfReader(chemin).pages]
        return "\n\n===== PAGE =====\n\n".join(pages)

    def _sauver_texte(self):
        contenu = self.pdf_zone.get("1.0", "end").strip()
        if not contenu:
            messagebox.showinfo("Rien à enregistrer", "Aucun texte extrait.")
            return
        try:
            import parametres
            dossier = parametres.dossier_cours()
        except Exception:
            dossier = None
        chemin = filedialog.asksaveasfilename(
            defaultextension=".txt", initialfile="cours.txt",
            initialdir=dossier,
            filetypes=[("Texte", "*.txt")])
        if chemin:
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(contenu)
            self.statut.set(f"Texte enregistré : {chemin}")

    # ---------------------------------------------------------- Actions 3
    def _rechercher(self):
        requete = self.requete_var.get().strip()
        if not requete:
            return
        sources = [n for n, v in self.cases_sources.items() if v.get()]
        self.btn_recherche.config(state="disabled")
        self.statut.set(f"Recherche « {requete} » en cours…")

        def apres(res, erreur):
            self.btn_recherche.config(state="normal")
            if erreur:
                messagebox.showerror("Erreur de recherche", erreur)
                self.statut.set("Échec de la recherche.")
                return
            self.psy_zone.delete("1.0", "end")
            self.psy_zone.insert("1.0", res)
            self.statut.set(f"Recherche « {requete} » terminée.")

        lancer_dans_thread(
            lambda: self._recherche_travail(requete, sources), apres)

    def _recherche_travail(self, requete, sources):
        import io
        from contextlib import redirect_stdout
        import psychodata
        buf = io.StringIO()
        with redirect_stdout(buf):
            res = psychodata.chercher(requete, sources or None)
            psychodata.afficher(requete, res)
        return buf.getvalue().strip()

    # ---------------------------------------------------------- Actions 4
    def _afficher_memoire(self):
        try:
            import memoire
            m = memoire.charger()
            conf = sum(1 for t in m["glossaire"].values()
                       if t.get("occurrences", 1) > 1)
            lignes = ["=== MÉMOIRE PSYCHODATA ===",
                      f"fiches enregistrées : {len(m['journal'])}",
                      f"termes au glossaire : {len(m['glossaire'])}",
                      f"auteurs connus      : {len(m['auteurs'])}",
                      f"termes confirmés 2x+: {conf}",
                      "", "--- historique ---"]
            for j in m["journal"][-10:]:
                lignes.append(f"  {j['date']}  {j['fichier']}  "
                              f"(police {j.get('police')}, "
                              f"{j['sections']} sections)")
            self.memoire_zone.delete("1.0", "end")
            self.memoire_zone.insert("1.0", "\n".join(lignes))
            self.statut.set("Mémoire à jour.")
        except Exception as e:
            self.memoire_zone.delete("1.0", "end")
            self.memoire_zone.insert("1.0", f"Erreur : {e}")

    def _voir_terme(self):
        terme = self.terme_var.get().strip().lower()
        if not terme:
            return
        try:
            import memoire
            m = memoire.charger()
            e = m["glossaire"].get(terme)
            self.memoire_zone.delete("1.0", "end")
            if e:
                self.memoire_zone.insert(
                    "1.0", json.dumps(e, ensure_ascii=False, indent=2))
            else:
                self.memoire_zone.insert(
                    "1.0", f"terme inconnu : {terme}\n"
                           f"({len(m['glossaire'])} termes connus)")
        except Exception as ex:
            messagebox.showerror("Erreur", str(ex))


if __name__ == "__main__":
    app = PsychodataApp()
    app.mainloop()
