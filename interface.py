# -*- coding: utf-8 -*-
"""
Interface graphique de Fiches-Révision — fiches de révision A5 recto/verso.

Onglets :
    1. Fiche        : charger/éditer le JSON, générer le .docx
    2. Cours (PDF)  : extraire le texte d'un PDF de cours
    3. Recherche    : rechercher dans les sources ouvertes
    4. Mémoire      : ce que le système a appris (glossaire, stats)
    5. Éditeur UE   : classer par UE, injecter définitions/concepts/auteurs,
                      options des dossiers

Lancement :
    python interface.py
"""

import json
import os
import re
import sys
import threading
import time
import traceback
import webbrowser

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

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
    """Exécute fn en arrière-plan, puis apres(resultat) dans l'interface.
    La barre de progression est activée pendant l'opération."""
    def travail():
        if racine is not None:
            racine.after(0, racine.demarrer_progression)
        try:
            res = fn()
            erreur = None
        except Exception as e:            # noqa
            res = None
            erreur = "".join(traceback.format_exc())

        def rappeler():
            if apres:
                apres(res, erreur)
            racine.arreter_progression()

        if racine is not None:
            racine.after(0, rappeler)
    t = threading.Thread(target=travail, daemon=True)
    t.start()


# Référence à la fenêtre principale, fixée par FichesRevisionApp.__init__ ;
# utilisée par lancer_dans_thread pour rappeler l'interface depuis un thread.
racine = None


def installer_module(paquet, progression=None):
    """Installe un module manquant avec le pip de l'interpréteur courant.
    Utile quand l'application est lancée avec un Python différent de
    celui utilisé pendant le développement."""
    import subprocess
    import sys
    if progression:
        progression(f"Installation de {paquet} (une seule fois)…")
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet",
                    paquet], timeout=600, check=True)


def ocr_pymupdf(doc, progression=None, dpi=200):
    """OCR français de chaque page (images rendues via PyMuPDF)."""
    import io
    import os

    import pytesseract
    from PIL import Image

    exe = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    pytesseract.pytesseract.tesseract_cmd = exe
    tessdata = os.path.join(os.environ.get("LOCALAPPDATA",
                                           os.path.expanduser("~")),
                            "Fiches-Revision", "tessdata")
    config = ""
    if os.path.isdir(tessdata):
        # Tesseract exige des slashs avant ; pas de guillemets (pas d'espaces)
        config = "--tessdata-dir " + tessdata.replace("\\", "/")
    langues = "fra+eng" if os.path.exists(
        os.path.join(tessdata, "fra.traineddata")) else "eng"

    pages_texte = []
    for i, page in enumerate(doc, 1):
        if progression:
            progression(f"OCR page {i}/{len(doc)}…")
        pix = page.get_pixmap(dpi=dpi)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        pages_texte.append(pytesseract.image_to_string(
            img, lang=langues, config=config) or "")
    return pages_texte


# ----------------------------------------------------------------------------
# Application
# ----------------------------------------------------------------------------


class SectionDialog(tk.Toplevel):
    """Éditeur visuel d'une section de fiche (ajout ou modification)."""

    TYPES = ("liste", "table", "texte", "attention")

    def __init__(self, parent, sec=None):
        super().__init__(parent)
        self.title("Éditer la section" if sec else "Nouvelle section")
        self.transient(parent)
        self.grab_set()
        self.resizable(False, False)
        self.resultat = None

        frm = ttk.Frame(self, padding=10)
        frm.pack(fill="both", expand=True)

        # face + type + numero
        r0 = ttk.Frame(frm); r0.pack(fill="x", pady=2)
        self.face_var = tk.StringVar(value="recto")
        ttk.Label(r0, text="Face :").pack(side="left")
        self.face_combo = ttk.Combobox(r0, textvariable=self.face_var,
                                       values=("recto", "verso"), width=8,
                                       state="readonly" if sec else "normal")
        self.face_combo.pack(side="left", padx=(2, 12))
        self.type_var = tk.StringVar(
            value=(sec.get("type", "liste") if sec else "liste"))
        ttk.Label(r0, text="Type :").pack(side="left")
        cb = ttk.Combobox(r0, textvariable=self.type_var, values=self.TYPES,
                          width=10, state="readonly")
        cb.pack(side="left", padx=2)
        cb.bind("<<ComboboxSelected>>", lambda e: self._construire_champs())
        ttk.Label(r0, text="N° :").pack(side="left", padx=(12, 2))
        self.num_var = tk.StringVar(
            value=str(sec.get("numero", "?")) if sec else "?")
        self.num_entry = ttk.Entry(r0, textvariable=self.num_var, width=4)
        self.num_entry.pack(side="left")

        # titre / sous-titre
        r1 = ttk.Frame(frm); r1.pack(fill="x", pady=2)
        ttk.Label(r1, text="Titre :", width=10).pack(side="left")
        self.titre_var = tk.StringVar(value=sec.get("titre", "") if sec else "")
        ttk.Entry(r1, textvariable=self.titre_var, width=52).pack(
            side="left", fill="x", expand=True)
        r2 = ttk.Frame(frm); r2.pack(fill="x", pady=2)
        ttk.Label(r2, text="Sous-titre :", width=10).pack(side="left")
        self.sous_var = tk.StringVar(
            value=sec.get("sous_titre", "") if sec else "")
        ttk.Entry(r2, textvariable=self.sous_var, width=52).pack(
            side="left", fill="x", expand=True)

        # aide contextuelle
        self.aide = tk.StringVar()
        ttk.Label(frm, textvariable=self.aide, foreground="#555",
                  justify="left").pack(anchor="w", pady=(6, 0))

        # zone multi-lignes
        self.zone = scrolledtext.ScrolledText(frm, width=64, height=10,
                                              wrap="word",
                                              font=("Segoe UI", 10))
        self.zone.pack(fill="both", expand=True, pady=4)

        # boutons
        r3 = ttk.Frame(frm); r3.pack(fill="x", pady=(6, 0))
        ttk.Button(r3, text="Annuler",
                   command=self.destroy).pack(side="right")
        ttk.Button(r3, text="Valider", command=self._valider).pack(
            side="right", padx=6)

        self._sec_orig = sec
        self._construire_champs()
        if sec:
            self._remplir_zone(sec)

    AIDES = {
        "liste": "Une entrée par ligne. Format « Terme : précision » "
                 "(le terme sera en gras), ou ligne simple pour une puce.",
        "table": "1re ligne : les colonnes, séparées par |.\n"
                 "Puis une ligne par enregistrement : cellule | cellule.",
        "texte": "Un paragraphe par bloc (une ligne vide entre deux).",
        "attention": "Le texte de mise en garde (affiché en italique sous "
                     "« Attention particulière »).",
    }

    def _construire_champs(self):
        t = self.type_var.get()
        self.aide.set(self.AIDES[t])
        visible = t != "attention"
        self.titre_var.set(self.titre_var.get() if visible else "")
        self.zone.delete("1.0", "end")

    def _remplir_zone(self, sec):
        t = sec.get("type", "liste")
        if t == "liste":
            lignes = []
            for it in sec.get("items", []):
                if isinstance(it, dict):
                    lignes.append("%s : %s" % (it.get("terme", ""),
                                               it.get("detail", "")))
                else:
                    lignes.append(str(it))
            self.zone.insert("1.0", "\n".join(lignes))
        elif t == "table":
            lignes = [" | ".join(sec.get("colonnes", []))]
            for row in sec.get("lignes", []):
                lignes.append(" | ".join(str(c) for c in row))
            self.zone.insert("1.0", "\n".join(lignes))
        elif t == "texte":
            self.zone.insert("1.0", "\n\n".join(sec.get("paragraphes", [])))
        elif t == "attention":
            self.zone.insert("1.0", sec.get("texte", ""))

    def _valider(self):
        t = self.type_var.get()
        sec = {"type": t}
        try:
            sec["numero"] = int(self.num_var.get())
        except ValueError:
            sec["numero"] = 0
        if t != "attention":
            titre = self.titre_var.get().strip()
            if not titre:
                messagebox.showwarning("Titre manquant",
                                       "Donne un titre à la section.")
                return
            sec["titre"] = titre
        sous = self.sous_var.get().strip()
        if sous:
            sec["sous_titre"] = sous
        contenu = self.zone.get("1.0", "end").strip()

        if t == "liste":
            items = []
            for ligne in contenu.split("\n"):
                ligne = ligne.strip()
                if not ligne:
                    continue
                if " : " in ligne:
                    terme, detail = ligne.split(" : ", 1)
                    items.append({"terme": terme.strip(),
                                  "detail": detail.strip()})
                else:
                    items.append(ligne)
            sec["items"] = items
        elif t == "table":
            lignes = [l for l in contenu.split("\n") if l.strip()]
            if not lignes:
                messagebox.showwarning("Tableau vide",
                                       "Indique au moins les colonnes.")
                return
            sec["colonnes"] = [c.strip() for c in lignes[0].split("|")]
            sec["lignes"] = [[c.strip() for c in l.split("|")]
                             for l in lignes[1:]]
        elif t == "texte":
            sec["paragraphes"] = [p.strip() for p in contenu.split("\n\n")
                                  if p.strip()]
        elif t == "attention":
            sec["texte"] = contenu
            sec.pop("numero", None)
        self.resultat = sec
        self.destroy()


class FichesRevisionApp(tk.Tk):
    def __init__(self):
        super().__init__()
        try:
            import icones
            self.title(icones.titre_fenetre("fiches de révision A5"))
            icones.appliquer(self)
        except Exception:
            self.title("Fiches-Révision — fiches de révision A5")
        self.geometry("980x680")
        self.minsize(860, 600)

        global racine
        racine = self

        self.chemin_json = None
        self.data = json.loads(MODELE_JSON)
        self._construire_ui()
        self._ecrire_chemin_app()
        self._premier_lancement()

    def _ecrire_chemin_app(self):
        """Rend le chemin de l'application connu des scripts du skin."""
        base = os.path.join(os.environ.get("LOCALAPPDATA",
                                           os.path.expanduser("~")),
                            "Fiches-Revision")
        try:
            os.makedirs(base, exist_ok=True)
            with open(os.path.join(base, "chemin_app.txt"), "w",
                      encoding="utf-8") as f:
                f.write(DOSSIER)
        except OSError:
            pass
        # màj du skin s'il est installé à l'emplacement standard
        res = os.path.join(os.path.expanduser("~"), "Documents", "Rainmeter",
                           "Skins", "Fiches-Revision", "@Resources")
        if os.path.isdir(res):
            try:
                with open(os.path.join(res, "chemin_app.txt"), "w",
                          encoding="utf-8") as f:
                    f.write(DOSSIER)
            except OSError:
                pass

    def _premier_lancement(self):
        """Première ouverture : l'utilisateur choisit SA discipline —
        l'application est générique, c'est lui qui l'entraîne."""
        try:
            import parametres
            p = parametres.charger()
        except Exception:
            return
        if p.get("discipline"):
            return
        disc = simpledialog.askstring(
            "Bienvenue — votre Encyclo",
            "Dans quelle discipline allez-vous entraîner l'application ?\n\n"
            "Exemples : Administration systèmes et réseaux, Psychologie, "
            "Droit, Médecine…\n\n(Ce choix peut être changé plus tard via "
            "les UE dans l'onglet Fiche.)",
            parent=self)
        if disc and disc.strip():
            disc = disc.strip()
            p["discipline"] = disc
            ues = p.get("ues") or ["Général"]
            if disc not in ues:
                ues.insert(1, disc)     # juste après « Général »
            p["ues"] = ues
            try:
                parametres.sauvegarder(p)
                self.f_ue_combo["values"] = parametres.ues()
                self.f_ue.set(disc)
            except Exception:
                pass
            self.statut.set(f"Discipline choisie : {disc} — nourrissez "
                            "votre Encyclo !")
        # nom de l'application proposé au passage
        try:
            import icones
            nom = simpledialog.askstring(
                "Personnaliser",
                "Nom affiché de l'application ?\n(vide = garder "
                f"« {icones.nom_app()} »)",
                parent=self)
            if nom and nom.strip():
                icones.enregistrer(nom.strip(), None)
                self.title(icones.titre_fenetre("fiches de révision A5"))
        except Exception:
            pass

    # ------------------------------------------------------------------ UI
    def _construire_ui(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        self.statut = tk.StringVar(value="Prêt.")
        barre = ttk.Label(self, textvariable=self.statut, relief="sunken",
                          anchor="w", padding=(6, 3))
        barre.pack(fill="x", side="bottom")

        # Barre de progression (opérations longues : extraction, OCR, génération)
        self.progression = ttk.Progressbar(self, mode="indeterminate",
                                           maximum=100)
        self.progression.pack(fill="x", side="bottom")

        self._onglet_assistant()
        self._onglet_fiches()
        self._onglet_recherche()
        self._onglet_memoire()
        self._onglet_editeur()
        self._onglet_json()
        self.notebook.bind("<<NotebookTabChanged>>", self._sync_onglets)
        self._remplir_formulaire()

    def demarrer_progression(self):
        """Anime la barre de progression (opération longue en cours)."""
        self.progression.start(12)

    def arreter_progression(self):
        """Arrête et vide la barre de progression."""
        try:
            self.progression.stop()
        except tk.TclError:
            pass    # fenêtre déjà fermée

    def _zone_texte(self, parent, hauteur=18):
        zone = scrolledtext.ScrolledText(parent, wrap="word", height=hauteur,
                                         font=("Consolas", 10))
        zone.pack(fill="both", expand=True)
        return zone

    # ------------------------------------------------------------- Onglet 1
    def _ouvrir_flet(self):
        """Lance la fenêtre Flet (aperçu live) en parallèle, sans bloquer."""
        import subprocess
        import sys
        ici = os.path.dirname(os.path.abspath(__file__))
        lanceur = os.path.join(ici, "fiche_gui.py")
        if not os.path.exists(lanceur):
            messagebox.showinfo(
                "Indisponible",
                "Le module Flet (aperçu live) n'est pas installé ici.\n"
                "Il fait partie de la refonte en cours (branche flet).")
            return
        try:
            import flet  # noqa: F401
        except ImportError:
            messagebox.showinfo(
                "Module Flet absent",
                "Le paquet « flet » n'est pas installé.\n\nInstallez-le "
                "avec :  python -m pip install flet")
            return
        subprocess.Popen([sys.executable, lanceur], cwd=ici,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW",
                                               0))

    def _onglet_assistant(self):
        """Assistant visuel : la fiche se construit au formulaire, sans JSON."""
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  Fiche  ")

        # ---- nouvelle interface Flet (aperçu live) — phase 1 de la refonte
        ttk.Button(onglet, text="✨ Nouvelle interface (aperçu live)",
                   command=self._ouvrir_flet).pack(anchor="e", pady=(0, 4))

        # ---- cours (PDF) : extraction + options, intégré à la fiche
        pdf = ttk.LabelFrame(
            onglet, text="Documents de cours — extraire puis générer la fiche",
            padding=6)
        pdf.pack(fill="x")
        r_pdf = ttk.Frame(pdf); r_pdf.pack(fill="x", pady=2)
        ttk.Button(r_pdf, text="Choisir des documents…",
                   command=self._choisir_pdf).pack(side="left")
        ttk.Label(r_pdf, foreground="#888",
                  text="(PDF, Word, OneNote, texte — plusieurs possibles)"
                  ).pack(side="left", padx=4)
        self.chemin_pdf = tk.StringVar(value="")
        ttk.Label(r_pdf, textvariable=self.chemin_pdf, foreground="#555"
                  ).pack(side="left", padx=8)
        r_opt = ttk.Frame(pdf); r_opt.pack(fill="x", pady=2)
        ttk.Label(r_opt, text="Extraire :").pack(side="left")
        self.cases_extraction = {}
        for cat in ("notions", "définitions", "théories", "auteurs",
                    "courants de psychologie"):
            var = tk.BooleanVar(value=True)
            ttk.Checkbutton(r_opt, text=cat, variable=var).pack(side="left",
                                                               padx=3)
            self.cases_extraction[cat] = var
        ttk.Button(r_opt, text="Extraire et remplir la fiche",
                   command=self._extraire_et_remplir).pack(side="left",
                                                           padx=(10, 4))
        ttk.Button(r_opt, text="Voir / enregistrer le texte",
                   command=self._sauver_texte).pack(side="left")
        r_wiki = ttk.Frame(pdf); r_wiki.pack(fill="x", pady=2)
        self.btn_wiki = ttk.Button(
            r_wiki, text="Compléter depuis Wikipédia (cases vides ou vagues)",
            command=self._completer_wikipedia)
        self.btn_wiki.pack(side="left")
        ttk.Label(r_wiki, foreground="#555",
                  text="— remplit Définitions, Objet des théories et "
                       "Apport des auteurs/courants (connexion requise)"
                  ).pack(side="left", padx=6)

        # ---- en-tête de fiche
        ent = ttk.LabelFrame(onglet, text="En-tête de la fiche", padding=6)
        ent.pack(fill="x", pady=(6, 0))
        r1 = ttk.Frame(ent); r1.pack(fill="x", pady=2)
        ttk.Label(r1, text="Titre :", width=14).pack(side="left")
        self.f_titre = tk.StringVar()
        ttk.Entry(r1, textvariable=self.f_titre).pack(
            side="left", fill="x", expand=True)
        r2 = ttk.Frame(ent); r2.pack(fill="x", pady=2)
        ttk.Label(r2, text="Sous-titre :", width=14).pack(side="left")
        self.f_sous_titre = tk.StringVar()
        ttk.Entry(r2, textvariable=self.f_sous_titre).pack(
            side="left", fill="x", expand=True)
        r3 = ttk.Frame(ent); r3.pack(fill="x", pady=2)
        ttk.Label(r3, text="UE :", width=14).pack(side="left")
        self.f_ue = tk.StringVar()
        self.f_ue_combo = ttk.Combobox(r3, textvariable=self.f_ue, width=28,
                                       postcommand=self._maj_ues_assistant)
        self.f_ue_combo.pack(side="left")
        ttk.Label(r3, foreground="#555",
                  text="(classe automatiquement les connaissances de la "
                       "fiche dans cette UE)").pack(side="left", padx=6)

        # ---- repères
        met = ttk.LabelFrame(onglet, text="Repères", padding=6)
        met.pack(fill="x", pady=4)
        r = ttk.Frame(met); r.pack(fill="x", pady=1)
        ttk.Label(r, text="N° CM / Séance :", width=14).pack(side="left")
        self.f_numero = tk.StringVar()
        ttk.Entry(r, textvariable=self.f_numero, width=20).pack(side="left")

        # ---- sections
        sec = ttk.LabelFrame(
            onglet, text="Sections (double-clic pour éditer)", padding=6)
        sec.pack(fill="both", expand=True, pady=4)
        cadre = ttk.Frame(sec); cadre.pack(fill="both", expand=True)
        cols = ("face", "num", "type", "titre")
        self.arbre_sections = ttk.Treeview(cadre, columns=cols,
                                           show="headings", height=9)
        for col, titre, largeur in (("face", "Face", 55),
                                    ("num", "N°", 30),
                                    ("type", "Type", 80),
                                    ("titre", "Titre", 430)):
            self.arbre_sections.heading(col, text=titre)
            self.arbre_sections.column(col, width=largeur,
                                       anchor="center" if col in ("face",
                                                                  "num",
                                                                  "type")
                                       else "w")
        self.arbre_sections.pack(side="left", fill="both", expand=True)
        self.arbre_sections.bind("<Double-1>",
                                 lambda e: self._editer_section_dialog())
        asc = ttk.Scrollbar(cadre, orient="vertical",
                            command=self.arbre_sections.yview)
        self.arbre_sections.configure(yscrollcommand=asc.set)
        asc.pack(side="left", fill="y")

        barre_sec = ttk.Frame(sec)
        barre_sec.pack(fill="x", pady=(4, 0))
        for texte, cmd in (
                ("Ajouter une section…",
                 lambda: self._editer_section_dialog()),
                ("Éditer", self._editer_section_dialog),
                ("Supprimer", self._supprimer_section),
                ("▲", lambda: self._bouger_section(-1)),
                ("▼", lambda: self._bouger_section(1))):
            ttk.Button(barre_sec, text=texte, command=cmd
                       ).pack(side="left", padx=(0, 4))

        # ---- génération
        bas = ttk.Frame(onglet)
        bas.pack(fill="x", pady=6)
        ttk.Label(bas, text="Police :").pack(side="left")
        self.police_var = tk.StringVar(
            value="(auto — suggérée par la mémoire)")
        ttk.Combobox(bas, textvariable=self.police_var, width=30,
                     values=["(auto — suggérée par la mémoire)",
                             "6.0", "6.5", "7.0", "7.5"],
                     state="readonly").pack(side="left", padx=4)
        self.btn_generer = ttk.Button(bas, text="Générer la fiche .docx",
                                      command=self._generer)
        self.btn_generer.pack(side="left", padx=8)
        ttk.Button(bas, text="Enregistrer le JSON",
                   command=self._sauver_json).pack(side="left")
        ttk.Button(bas, text="Nouvelle fiche (vierge)",
                   command=self._nouveau_modele).pack(side="left", padx=4)
        ttk.Button(bas, text="Ouvrir le dossier de sortie",
                   command=lambda: os.startfile(
                       parametres.dossier_fiches())).pack(side="left",
                                                          padx=4)
        self.journal_fiche = tk.StringVar(value="")
        ttk.Label(onglet, textvariable=self.journal_fiche, foreground="#555"
                  ).pack(anchor="w")

    def _maj_ues_assistant(self):
        try:
            import parametres
            self.f_ue_combo["values"] = parametres.ues()
        except Exception:
            self.f_ue_combo["values"] = ["Général"]

    # ---------------------------------------------- synchronisation données
    def _remplir_formulaire(self):
        d = self.data
        self.f_titre.set(d.get("titre", ""))
        self.f_sous_titre.set(d.get("sous_titre", ""))
        self.f_ue.set(d.get("ue", "Général"))
        self._maj_ues_assistant()
        self.f_numero.set(d.get("meta", {}).get("N° CM / Séance", ""))
        self._maj_arbre_sections()

    def _formulaire_vers_data(self):
        numero = self.f_numero.get().strip()
        if numero:
            self.data["meta"] = {"N° CM / Séance": numero}
        elif "meta" in self.data:
            del self.data["meta"]
        self.data["titre"] = self.f_titre.get().strip()
        self.data["sous_titre"] = self.f_sous_titre.get().strip()
        self.data["ue"] = self.f_ue.get().strip() or "Général"

    def _maj_arbre_sections(self):
        for i in self.arbre_sections.get_children():
            self.arbre_sections.delete(i)
        for face in ("recto", "verso"):
            for idx, s in enumerate(self.data.get(face, [])):
                self.arbre_sections.insert("", "end", iid="%s:%d" % (face, idx),
                                           values=(
                    face, s.get("numero", "?"), s.get("type", "liste"),
                    s.get("titre") or ("Attention particulière"
                                       if s.get("type") == "attention"
                                       else "")))

    def _editer_section_dialog(self):
        sel = self.arbre_sections.selection()
        if sel:
            face, idx = sel[0].split(":")
            idx = int(idx)
            sec = self.data[face][idx]
        else:
            face, idx, sec = None, None, None
        dial = SectionDialog(self, sec)
        self.wait_window(dial)
        if dial.resultat is None:
            return
        nouvelle = dial.resultat
        if face is None:
            cible = dial.face_var.get() or "recto"
            self.data.setdefault(cible, []).append(nouvelle)
        else:
            self.data[face][idx] = nouvelle
        self._maj_arbre_sections()
        self.statut.set("Section enregistrée.")

    def _supprimer_section(self):
        sel = self.arbre_sections.selection()
        if not sel:
            messagebox.showinfo("Aucune sélection",
                                "Sélectionne une section du tableau.")
            return
        face, idx = sel[0].split(":")
        if messagebox.askyesno(
                "Supprimer",
                "Supprimer la section %s n°%s ?" % (
                    face, self.arbre_sections.item(sel[0])["values"][1])):
            del self.data[face][int(idx)]
            self._maj_arbre_sections()

    def _bouger_section(self, delta):
        sel = self.arbre_sections.selection()
        if not sel:
            return
        face, idx = sel[0].split(":")
        idx = int(idx)
        nouveau = idx + delta
        if 0 <= nouveau < len(self.data[face]):
            lst = self.data[face]
            lst[idx], lst[nouveau] = lst[nouveau], lst[idx]
            self._maj_arbre_sections()
            self.arbre_sections.selection_set("%s:%d" % (face, nouveau))

    # ------------------------------------------------------------- Onglet 6
    def _onglet_json(self):
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  JSON (avancé)  ")

        haut = ttk.Frame(onglet)
        haut.pack(fill="x")
        ttk.Button(haut, text="Appliquer ce JSON à la fiche",
                   command=self._appliquer_json).pack(side="left")
        ttk.Button(haut, text="Recharger depuis le formulaire",
                   command=self._maj_zone_json).pack(side="left", padx=4)
        ttk.Button(haut, text="Charger un fichier JSON…",
                   command=self._charger_json).pack(side="left")
        ttk.Label(haut, foreground="#555",
                  text="(pour les réglages fins — l'assistant suffit "
                       "normalement)").pack(side="left", padx=8)

        ttk.Label(onglet, text="Contenu de la fiche (JSON, éditable) :"
                  ).pack(anchor="w", pady=(8, 2))
        self.json_zone = self._zone_texte(onglet)

    def _sync_onglets(self, e=None):
        onglet = self.notebook.tab(self.notebook.select(), "text")
        if "JSON" in onglet:
            self._maj_zone_json()

    def _maj_zone_json(self):
        self.json_zone.delete("1.0", "end")
        self.json_zone.insert(
            "1.0", json.dumps(self.data, ensure_ascii=False, indent=2))

    def _appliquer_json(self):
        try:
            self.data = json.loads(self.json_zone.get("1.0", "end"))
        except json.JSONDecodeError as e:
            messagebox.showerror("JSON invalide",
                                 "Le JSON a une erreur :\n" + str(e))
            return
        self._remplir_formulaire()
        self.statut.set("JSON appliqué à la fiche.")

    # ------------------------------------------------------------- Onglet 2
    # ---------------------------------------------------------------- Onglet
    def _onglet_fiches(self):
        """Fiches déjà générées : consulter, ouvrir dans Word, recharger
        le JSON correspondant dans l'éditeur, supprimer."""
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  Fiches  ")

        haut = ttk.Frame(onglet)
        haut.pack(fill="x", pady=(0, 4))
        ttk.Button(haut, text="Actualiser",
                   command=self._rafraichir_fiches).pack(side="left")
        ttk.Button(haut, text="Ouvrir dans Word",
                   command=self._ouvrir_fiche).pack(side="left", padx=6)
        ttk.Button(haut, text="Ouvrir le JSON dans l'éditeur",
                   command=self._charger_fiche_json).pack(side="left")
        ttk.Button(haut, text="Ouvrir le dossier",
                   command=self._ouvrir_dossier_fiches).pack(side="left",
                                                             padx=6)
        ttk.Button(haut, text="Supprimer",
                   command=self._supprimer_fiche).pack(side="left")

        cadre = ttk.Frame(onglet)
        cadre.pack(fill="both", expand=True)
        cols = ("nom", "date", "taille", "json")
        self.arbre_fiches = ttk.Treeview(cadre, columns=cols,
                                         selectmode="browse")
        self.arbre_fiches.heading("nom", text="Fiche (.docx)")
        self.arbre_fiches.heading("date", text="Générée le")
        self.arbre_fiches.heading("taille", text="Taille")
        self.arbre_fiches.heading("json", text="JSON associé")
        self.arbre_fiches.column("nom", width=340, stretch=True)
        self.arbre_fiches.column("date", width=140, anchor="center")
        self.arbre_fiches.column("taille", width=80, anchor="e")
        self.arbre_fiches.column("json", width=160, stretch=True)
        scroll = ttk.Scrollbar(cadre, command=self.arbre_fiches.yview)
        self.arbre_fiches.configure(yscrollcommand=scroll.set)
        self.arbre_fiches.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.arbre_fiches.bind("<Double-1>",
                               lambda e: self._ouvrir_fiche())

        self._rafraichir_fiches()

    def _dossier_fiches_courant(self):
        try:
            import parametres
            return parametres.dossier_fiches()
        except Exception:
            return DOSSIER

    def _rafraichir_fiches(self):
        """Liste les .docx du dossier des fiches, du plus récent."""
        self.arbre_fiches.delete(*self.arbre_fiches.get_children())
        dossier = self._dossier_fiches_courant()
        entrees = []
        try:
            for nom in os.listdir(dossier):
                if not nom.lower().endswith(".docx"):
                    continue
                if nom.startswith("~$"):        # fichier temporaire Word
                    continue
                chemin = os.path.join(dossier, nom)
                st = os.stat(chemin)
                entrees.append((st.st_mtime, nom, chemin, st.st_size))
        except OSError as exc:
            self.statut.set(f"Dossier fiches inaccessible : {exc}")
            return
        entrees.sort(reverse=True)
        for mtime, nom, chemin, taille in entrees:
            quand = time.strftime("%d/%m/%Y %H:%M", time.localtime(mtime))
            ko = f"{taille / 1024:.0f} Ko"
            json_assoc = "oui" if os.path.exists(
                os.path.join(dossier, nom.rsplit(".", 1)[0] + ".json")
            ) else ""
            self.arbre_fiches.insert("", "end", iid=chemin,
                                     values=(nom, quand, ko, json_assoc))
        n = len(entrees)
        self.statut.set(f"{n} fiche(s) générée(s) dans {dossier}.")

    def _fiche_selectionnee(self):
        sel = self.arbre_fiches.selection()
        return sel[0] if sel else None

    def _ouvrir_fiche(self):
        chemin = self._fiche_selectionnee()
        if not chemin:
            messagebox.showinfo("Aucune fiche",
                                "Sélectionnez d'abord une fiche.")
            return
        try:
            os.startfile(chemin)            # ouvre avec l'appli par défaut
        except OSError as exc:
            messagebox.showerror("Ouverture impossible", str(exc))

    def _charger_fiche_json(self):
        """Recharge le JSON de la fiche sélectionnée dans l'onglet Fiche."""
        chemin = self._fiche_selectionnee()
        if not chemin:
            messagebox.showinfo("Aucune fiche",
                                "Sélectionnez d'abord une fiche.")
            return
        json_path = chemin.rsplit(".", 1)[0] + ".json"
        if not os.path.exists(json_path):
            messagebox.showinfo(
                "JSON absent",
                f"Aucun JSON enregistré pour cette fiche :\n{json_path}\n\n"
                "(Enregistrez la fiche en JSON depuis l'onglet Fiche.)")
            return
        try:
            with open(json_path, encoding="utf-8") as f:
                self.data = json.load(f)
            self.chemin_json = json_path
            self._remplir_formulaire()
            self.notebook.select(0)         # retour sur l'onglet Fiche
            self.statut.set(f"JSON rechargé : {os.path.basename(json_path)}")
        except Exception as exc:
            messagebox.showerror("Chargement impossible", str(exc))

    def _ouvrir_dossier_fiches(self):
        try:
            os.startfile(self._dossier_fiches_courant())
        except OSError as exc:
            messagebox.showerror("Ouverture impossible", str(exc))

    def _supprimer_fiche(self):
        chemin = self._fiche_selectionnee()
        if not chemin:
            messagebox.showinfo("Aucune fiche",
                                "Sélectionnez d'abord une fiche.")
            return
        if not messagebox.askyesno(
                "Supprimer",
                f"Supprimer définitivement « {os.path.basename(chemin)} » ?"):
            return
        try:
            os.remove(chemin)
        except PermissionError:
            messagebox.showerror(
                "Fichier verrouillé",
                "La fiche est ouverte (dans Word ?) : fermez-la, puis "
                "supprimez à nouveau.")
            return
        except OSError as exc:
            messagebox.showerror("Suppression impossible", str(exc))
            return
        self._rafraichir_fiches()
        self.statut.set(f"Fiche supprimée : {os.path.basename(chemin)}")

    # ------------------------------------------------------------- Onglet 2
    def _onglet_recherche(self):
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  Recherche  ")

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

        # --- personnalisation (nom de l'appli + icône)
        cadre_perso = ttk.LabelFrame(onglet, text="Personnalisation",
                                     padding=8)
        cadre_perso.pack(fill="x", pady=(6, 0))
        ligne_nom = ttk.Frame(cadre_perso)
        ligne_nom.pack(fill="x")
        ttk.Label(ligne_nom, text="Nom de l'application :").pack(side="left")
        self.var_nom_app = tk.StringVar(value=self._nom_app_actuel())
        ttk.Entry(ligne_nom, textvariable=self.var_nom_app, width=28
                  ).pack(side="left", padx=6)
        self.btn_perso = ttk.Button(cadre_perso, text="Enregistrer",
                                    command=self._enregistrer_perso)
        self.btn_perso.pack(anchor="w", pady=(6, 0))

        ligne_icones = ttk.Frame(cadre_perso)
        ligne_icones.pack(fill="x", pady=(6, 0))
        ttk.Label(ligne_icones, text="Icône :").pack(side="left")
        self._refs_icones = []
        try:
            import icones
            cle_actuelle = icones.cle_icone()
            self.var_icone = tk.StringVar(value=cle_actuelle)
            for cle, libelle in icones.ICONES.items():
                img = icones.vignette(cle, taille=24)
                rb = ttk.Radiobutton(ligne_icones, variable=self.var_icone,
                                     value=cle, command=self._changer_icone)
                if img is not None:
                    self._refs_icones.append(img)
                    rb.configure(image=img, compound="left", padding=(2, 2))
                else:
                    rb.configure(text=libelle)
                rb.pack(side="left", padx=3)
        except Exception:
            pass
        self.lbl_perso = ttk.Label(cadre_perso, text="", foreground="#2a7a3b")
        self.lbl_perso.pack(anchor="w", pady=(4, 0))

    def _nom_app_actuel(self):
        try:
            import icones
            return icones.nom_app()
        except Exception:
            return "Fiches-Révision"

    def _enregistrer_perso(self):
        try:
            import icones
            icones.enregistrer(self.var_nom_app.get(),
                               self.var_icone.get())
            self.title(icones.titre_fenetre("fiches de révision A5"))
            self.lbl_perso.configure(
                text=f"Enregistré : « {icones.nom_app()} »")
        except Exception as exc:
            self.lbl_perso.configure(text=f"Échec : {exc}",
                                     foreground="#a33")

    def _changer_icone(self):
        try:
            import icones
            icones.appliquer(self, self.var_icone.get())
        except Exception:
            pass

    # ------------------------------------------------------------- Onglet 4
    def _onglet_memoire(self):
        """Mémoire = glossaire (par lettre) + historique des fiches."""
        onglet = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(onglet, text="  Mémoire  ")

        try:
            import glossaire_gui
            cadre = ttk.LabelFrame(
                onglet, text="Glossaire appris — classé par lettre",
                padding=4)
            cadre.pack(fill="both", expand=True)
            glossaire_gui.GlossaireFrame(cadre).pack(fill="both",
                                                     expand=True)
        except Exception as exc:
            ttk.Label(onglet, foreground="#a33",
                      text=f"Glossaire indisponible : {exc}"
                      ).pack(anchor="w")

        journal = ttk.LabelFrame(onglet, text="Historique des fiches",
                                 padding=4)
        journal.pack(fill="x", side="bottom")
        self.memoire_zone = self._zone_texte(journal, hauteur=7)
        self._afficher_memoire()

    def _ouvrir_glossaire(self):
        """Ouvre la fenêtre de consultation du glossaire (par lettre)."""
        import subprocess
        exe = os.path.join(os.path.dirname(sys.executable),
                           "pythonw.exe") if sys.executable.endswith(
                               "python.exe") else sys.executable
        subprocess.Popen([exe, os.path.join(DOSSIER, "glossaire_gui.py")],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW",
                                               0))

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
                  text="Astuce : la recherche Wikipedia (onglet Recherche) "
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
            import recherche
            return recherche.resume(terme)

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
        try:
            with open(chemin, encoding="utf-8") as f:
                self.data = json.load(f)
        except json.JSONDecodeError as e:
            messagebox.showerror("JSON invalide",
                                 "Le JSON a une erreur :\n" + str(e))
            return
        self.chemin_json = chemin
        self._remplir_formulaire()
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
        self._formulaire_vers_data()
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(json.dumps(self.data, ensure_ascii=False, indent=2))
        self.chemin_json = chemin
        self.statut.set(f"JSON enregistré : {chemin}")

    def _nouveau_modele(self):
        self.data = json.loads(MODELE_JSON)
        self.chemin_json = None
        self._remplir_formulaire()
        self.statut.set("Nouvelle fiche (modèle vierge).")

    def _generer(self):
        self._formulaire_vers_data()
        data = self.data
        police = self.police_var.get()
        police = None if police.startswith("(auto") else float(police)

        def apres(res, erreur):
            self.btn_generer.config(state="normal")
            if erreur:
                if "PermissionError" in erreur:
                    messagebox.showerror(
                        "Fichier verrouillé",
                        "Le fichier .docx est déjà ouvert (dans Word ?).\n"
                        "Fermez-le, puis relancez la génération.\n\n"
                        "Astuce : une copie « (2) » est proposée "
                        "automatiquement quand c'est possible.")
                else:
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
        # si le .docx est ouvert dans Word (PermissionError), on réessaie
        # sous un nom alternatif « ma_fiche (2).docx » plutôt que d'échouer
        essai, n = sortie, 1
        while True:
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    generateur_docx.generate(data, essai, police)
                break
            except PermissionError:
                n += 1
                if n > 10:
                    raise PermissionError(
                        f"Impossible d'enregistrer : « {base}.docx » est "
                        "déjà ouvert (dans Word ?). Fermez-le, puis "
                        "relancez la génération.") from None
                essai = os.path.join(dossier, f"{base} ({n}).docx")
        # auto-sauvegarde de la fiche en JSON à côté du .docx : la fiche
        # reste rechargeable/éditable, et la mémoire garde l'entraînement
        json_path = essai[:-5] + ".json"
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.chemin_json = json_path
        except OSError:
            json_path = ""
        return essai, buf.getvalue().strip()

    # ------------------------------------------- complétion Wikipédia
    def _completer_wikipedia(self):
        """Remplit les cases vides/trop vagues des tables de la fiche
        (Définitions, Objet des théories, Apport des auteurs/courants)
        avec le résumé Wikipédia de chaque terme (thread + progression)."""
        if not (self.data.get("recto") or self.data.get("verso")):
            messagebox.showinfo("Fiche vide",
                                "Rien à compléter : la fiche est vide.")
            return
        self.btn_wiki.configure(state="disabled")
        self.btn_generer.configure(state="disabled")
        self.statut.set("Complétion Wikipédia…")
        self.demarrer_progression()

        def progression(msg):
            self.after(0, lambda: self.statut.set(msg))

        def apres(res, erreur):
            self.arreter_progression()
            self.btn_wiki.configure(state="normal")
            self.btn_generer.configure(state="normal")
            if erreur:
                messagebox.showerror("Erreur Wikipédia", erreur)
                self.statut.set("Échec de la complétion.")
                return
            completes, introuvables = res
            self._maj_arbre_sections()
            self.statut.set(f"Wikipédia : {completes} entrées complétées, "
                            f"{len(introuvables)} introuvables.")
            self.journal_fiche.set(
                f"Wikipédia : {completes} entrées complétées."
                + (" Introuvables : " + ", ".join(introuvables[:8])
                   + ("…" if len(introuvables) > 8 else "") + "."
                   if introuvables else ""))

        lancer_dans_thread(
            lambda: self._completer_travail(progression), apres)

    @staticmethod
    def _case_a_completer(cellule):
        """Case vide, trop courte ou visiblement tronquée."""
        c = (cellule or "").strip()
        if len(c) < 30:
            return True
        # phrase coupée : se termine par une préposition/conjonction
        return bool(re.search(r"\S+\s+(?:à|aux|a|de|du|des|la|le|les|"
                              r"l'|d'|en|sur|pour|par|et|chez|dans|ou)$",
                              c, re.IGNORECASE))

    def _completer_travail(self, progression=None):
        import time
        import urllib.error
        import apprendre_wiki

        def phrase(extrait, limite=220):
            """1-2 premières phrases, propre et tronquée net."""
            t = " ".join((extrait or "").split())
            if t.startswith("Pour les articles homonymes"):
                t = ""
            if not t:
                return ""
            parties = re.split(r"(?<=\.)\s+", t)
            out = ""
            for p in parties:
                if len(out) + len(p) + 1 > limite and out:
                    break
                out = (out + " " + p).strip()
            if len(out) < limite and len(out) < len(t):
                pass
            return out

        cibles = []          # (section, index_ligne, index_colonne, terme)
        for face in ("recto", "verso"):
            for s in self.data.get(face, []):
                if s.get("type") != "table":
                    continue
                if s.get("titre") == "Schéma — étapes":
                    continue          # placeholder du modèle, pas un cours
                for i, ligne in enumerate(s.get("lignes", [])):
                    if not ligne:
                        continue
                    terme = (ligne[0] or "").strip()
                    if not terme:
                        continue
                    for j in range(1, len(ligne)):
                        if self._case_a_completer(ligne[j]):
                            cibles.append((s, i, j, terme))
        total, completes, introuvables = len(cibles), 0, []

        def interroger(recherche):
            """resume_wikipedia avec 3 essais (Wikipédia renvoie 429 si
            les appels sont rapprochés)."""
            import urllib.error
            pause = 4.0
            for essai in range(3):
                try:
                    return apprendre_wiki.resume_wikipedia(recherche)
                except urllib.error.HTTPError as e:
                    if e.code != 429 or essai == 2:
                        raise
                    time.sleep(pause)
                    pause *= 2
            raise RuntimeError("inaccessible")

        ue = self.data.get("ue", "Général")
        for k, (s, i, j, terme) in enumerate(cibles, 1):
            if progression:
                progression(f"Wikipédia {k}/{total} : {terme}…")
            # dates « William James (1842-1910) » et majuscule initiale
            recherche = re.sub(r"\s*\(\s*\d{4}\s*(?:-\s*\d{4})?\s*\)\s*$",
                               " ", terme).strip()
            if not recherche[0].isupper():
                recherche = recherche[0].upper() + recherche[1:]
            try:
                _titre, extrait = interroger(recherche)
                texte = phrase(extrait)
                # page d'homonymie (« nom de famille », « peut désigner ») :
                # ne pas remplir avec du contenu hors sujet
                debut = texte[:90].lower()
                if ("nom de famille" in debut or "peut désigner" in debut
                        or "homonymie" in debut
                        or "notamment porté par" in debut):
                    raise ValueError("homonymie")
                if not texte:
                    raise ValueError("résumé vide")
            except Exception:
                introuvables.append(terme)
                time.sleep(1.0)          # évite le 429 de Wikipédia
                continue
            s["lignes"][i][j] = texte
            completes += 1
            # apprentissage : la définition enrichit aussi le glossaire
            try:
                import memoire
                memoire.injecter_ressource(ue, "definition", terme, texte)
            except Exception:
                pass
            time.sleep(1.2)              # évite le 429 de Wikipédia
        return completes, introuvables

    # ---------------------------------------------------------- Actions 2
    def _choisir_pdf(self):
        """Choix d'un ou plusieurs documents (PDF, Word, OneNote, texte)
        à extraire en une seule fiche."""
        import lire_documents
        chemins = filedialog.askopenfilenames(
            title="Choisir un ou plusieurs documents de cours",
            filetypes=lire_documents.MOTIF_FICHIERS)
        if not chemins:
            return
        self.chemins_documents = list(chemins)
        self.chemin_pdf.set(" + ".join(
            os.path.basename(c) for c in self.chemins_documents))
        self._texte_extrait = None
        n = len(self.chemins_documents)
        self.statut.set(f"{n} document(s) choisi(s) — cliquez "
                        "« Extraire et remplir la fiche ».")

    def _extraire_et_remplir(self):
        """Extrait le texte des documents choisis (barre de progression),
        analyse les notions/définitions/théories/auteurs/courants cochés,
        puis remplit les sections de la fiche."""
        chemins = getattr(self, "chemins_documents", [])
        if not chemins:
            messagebox.showinfo(
                "Aucun document",
                "Choisissez d'abord un ou plusieurs documents de cours "
                "(PDF, Word, OneNote, texte).")
            return
        self.statut.set("Extraction du texte…")
        self.demarrer_progression()
        self.btn_generer.configure(state="disabled")

        def progression(msg):
            self.after(0, lambda: self.statut.set(msg))

        def apres(res, erreur):
            self.arreter_progression()
            self.btn_generer.configure(state="normal")
            if erreur:
                messagebox.showerror("Erreur d'extraction", erreur)
                self.statut.set("Échec de l'extraction.")
                return
            self._texte_extrait = res
            self.statut.set(f"Texte extrait ({len(res)} caractères) : "
                            f"{len(chemins)} document(s).")
            self._remplir_sections_depuis_texte(res)

        def travail():
            import lire_documents
            return lire_documents.extraire_plusieurs(chemins, progression)

        lancer_dans_thread(travail, apres)

    def _remplir_sections_depuis_texte(self, texte):
        """Analyse le texte et construit les sections de la fiche."""
        import analyser_cours
        auteurs_connus = []
        discipline = ""
        try:
            import parametres
            discipline = parametres.charger().get("discipline") or ""
            import memoire
            m = memoire.charger()
            auteurs_connus = [e["nom"] for e in m.get("auteurs", {}).values()]
        except Exception:
            pass
        # l'appli est générique : la liste d'auteurs intégrée (psychologie)
        # ne sert que si la discipline s'y prête ; sinon, seuls les auteurs
        # appris par l'utilisateur sont recherchés
        if "psycho" in (discipline + " " + " ".join(auteurs_connus)).lower():
            defaut = None                      # liste intégrée
        else:
            defaut = []                        # générique
        res = analyser_cours.analyser(texte, auteurs_connus, defaut)
        cases = self.cases_extraction
        auto_titres = {"Concepts et notions clés",
                       "Notions et concepts clés", "Définitions",
                       "Théories, lois et modèles", "Auteurs et courants"}
        # retire les sections auto précédentes ( garde les sections manuelles )
        for face in ("recto", "verso"):
            self.data[face] = [s for s in self.data.get(face, [])
                               if s.get("titre") not in auto_titres]

        recto, verso = [], []
        if cases["notions"].get() and res["notions"]:
            recto.append({"type": "liste", "titre": "Concepts et notions clés",
                          "items": [{"terme": n, "detail": ""}
                                    for n in res["notions"]]})
        if cases["définitions"].get() and res["definitions"]:
            recto.append({"type": "table", "titre": "Définitions",
                          "colonnes": ["Terme", "Définition"],
                          "lignes": [[t, d] for t, d in res["definitions"]]})
        if cases["théories"].get() and res["theories"]:
            verso.append({"type": "table", "titre": "Théories, lois et modèles",
                          "colonnes": ["Théorie / Modèle", "Objet"],
                          "lignes": [[t, ""] for t in res["theories"]]})
        if (cases["auteurs"].get() or cases["courants de psychologie"].get()) \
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
        self.data["recto"] = recto + self.data.get("recto", [])
        n = 1
        for s in verso:
            s["face"] = "verso"
            s["numero"] = n
            n += 1
        self.data["verso"] = verso + self.data.get("verso", [])

        # --- détection de l'en-tête (n° CM, UE, titre) : champs vides only
        # (les textes d'exemple du modèle comptent comme vides)
        decouverts = []
        placeholder_titre = self.f_titre.get().strip() in (
            "CM N°X — Intitulé du cours", "…", "...")
        placeholder_st = self.f_sous_titre.get().strip() in (
            "Sous-titre / thème", "…", "...")
        placeholder_num = self.f_numero.get().strip() in ("...", "…", "")
        try:
            import parametres
            premier = getattr(self, "chemins_documents", [""])[0]
            en_tete = analyser_cours.detecter_en_tete(
                texte, os.path.basename(premier), parametres.ues())
        except Exception:
            en_tete = {}
        if en_tete.get("numero") and placeholder_num:
            self.f_numero.set(f"CM {en_tete['numero']}")
            decouverts.append(f"CM n°{en_tete['numero']}")
        if en_tete.get("ue") and self.f_ue.get().strip() in ("", "Général"):
            if en_tete["ue"] in (self.f_ue_combo["values"] or []):
                self.f_ue.set(en_tete["ue"])
                self._maj_ues_assistant()
                decouverts.append(f"UE « {en_tete['ue']} »")
        if en_tete.get("titre") and placeholder_titre:
            self.f_titre.set(en_tete["titre"])
            decouverts.append("titre")
        if en_tete.get("sous_titre") and placeholder_st:
            self.f_sous_titre.set(en_tete["sous_titre"])

        if not self.f_titre.get().strip() \
                or self.f_titre.get().strip() == "CM N°X — Intitulé du cours":
            premier = getattr(self, "chemins_documents", [""])[0]
            if premier:
                self.f_titre.set(os.path.splitext(os.path.basename(premier))[0])
        self._formulaire_vers_data()
        self._maj_arbre_sections()
        total = sum(len(res[k]) for k in ("notions", "theories", "auteurs",
                                          "courants")) \
            + len(res["definitions"])
        self.journal_fiche.set(
            f"Extraction : {len(res['definitions'])} définitions, "
            f"{len(res['notions'])} notions, {len(res['theories'])} "
            f"théories, {len(res['auteurs'])} auteurs, "
            f"{len(res['courants'])} courants — éditez puis générez.")
        if decouverts:
            self.journal_fiche.set(self.journal_fiche.get()
                                   + " Déduit : " + ", ".join(decouverts)
                                   + ".")
        self.statut.set(f"Fiche remplie ({total} éléments détectés).")

    def _extraire_travail(self, chemin, ocr_progression=None):
        """Extraction PyMuPDF (pypdf en repli) ; si le PDF est scanné
        (couche texte quasi vide), bascule automatiquement en OCR
        Tesseract français, page par page."""
        texte_pages = []
        avec_ocr = False
        try:
            try:
                import pymupdf
            except ImportError:
                installer_module("pymupdf", ocr_progression)
                import pymupdf
            with pymupdf.open(chemin) as doc:
                if doc.needs_pass:
                    doc.authenticate("")   # PDF « protégé » sans mot de passe
                for page in doc:
                    texte_pages.append(page.get_text("text") or "")
                total = len(texte_pages)
                if sum(len(t.strip()) for t in texte_pages) < 30 * total:
                    # PDF scanné : OCR
                    avec_ocr = True
                    texte_pages = ocr_pymupdf(doc, ocr_progression)
        except ImportError:
            try:
                from pypdf import PdfReader
            except ImportError:
                installer_module("pypdf", ocr_progression)
                from pypdf import PdfReader
            pages = [p.extract_text() or "" for p in PdfReader(chemin).pages]
            texte_pages = pages
        if ocr_progression and avec_ocr:
            ocr_progression("OCR terminé.")
        return "\n\n===== PAGE =====\n\n".join(texte_pages)

    def _sauver_texte(self):
        contenu = getattr(self, "_texte_extrait", None)
        if not contenu:
            messagebox.showinfo(
                "Rien à afficher",
                "Choisissez un PDF et lancez d'abord l'extraction.")
            return
        fenetre = tk.Toplevel(self)
        fenetre.title("Texte extrait du PDF")
        fenetre.geometry("760x520")
        zone = scrolledtext.ScrolledText(fenetre, wrap="word",
                                         font=("Consolas", 9))
        zone.pack(fill="both", expand=True, padx=6, pady=6)
        zone.insert("1.0", contenu)

        def enregistrer():
            try:
                import parametres
                dossier = parametres.dossier_cours()
            except Exception:
                dossier = None
            chemin = filedialog.asksaveasfilename(
                defaultextension=".txt", initialfile="cours.txt",
                initialdir=dossier, filetypes=[("Texte", "*.txt")])
            if chemin:
                with open(chemin, "w", encoding="utf-8") as f:
                    f.write(zone.get("1.0", "end").strip())
                self.statut.set(f"Texte enregistré : {chemin}")

        barre = ttk.Frame(fenetre, padding=6)
        barre.pack(fill="x")
        ttk.Button(barre, text="Enregistrer le texte (.txt)",
                   command=enregistrer).pack(side="right")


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
        import recherche
        buf = io.StringIO()
        with redirect_stdout(buf):
            res = recherche.chercher(requete, sources or None)
            recherche.afficher(requete, res)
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
        """(Conservé : recherche ponctuelle d'un terme via le glossaire.)"""
        pass


if __name__ == "__main__":
    app = FichesRevisionApp()
    app.mainloop()
