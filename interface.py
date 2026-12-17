# -*- coding: utf-8 -*-
"""
Interface graphique de Psychodata — fiches de révision A5 recto/verso.

Onglets :
    1. Fiche        : charger/éditer le JSON, générer le .docx
    2. Cours (PDF)  : extraire le texte d'un PDF de cours
    3. Psychodata   : rechercher dans les sources ouvertes
    4. Mémoire      : ce que le système a appris (glossaire, stats)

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
                   command=lambda: os.startfile(DOSSIER)).pack(side="left")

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
        chemin = self.chemin_json or filedialog.asksaveasfilename(
            defaultextension=".json", initialfile="ma_fiche.json",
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
        sortie = (self.chemin_json or "ma_fiche").rsplit(".", 1)[0] + ".docx"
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
        from pypdf import PdfReader
        pages = [p.extract_text() or "" for p in PdfReader(chemin).pages]
        return "\n\n===== PAGE =====\n\n".join(pages)

    def _sauver_texte(self):
        contenu = self.pdf_zone.get("1.0", "end").strip()
        if not contenu:
            messagebox.showinfo("Rien à enregistrer", "Aucun texte extrait.")
            return
        chemin = filedialog.asksaveasfilename(
            defaultextension=".txt", initialfile="cours.txt",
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
