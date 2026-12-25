# -*- coding: utf-8 -*-
"""
Fenêtre principale Flet du module Fiches — phase 1 de la refonte.

Layout : formulaire à gauche, APERÇU LIVE de la fiche à droite (fidèle
au .docx, même palette que generateur_docx.py).

Réutilise sans modification :
  lire_documents, analyser_cours, generateur_docx, memoire, parametres.
"""
import json
import os
import shutil
import threading
import time

import flet as ft

from . import apercu, logos, personnalisation, theme

try:
    import icones
except Exception:
    icones = None

try:
    import parametres
except Exception:
    parametres = None

# Vue affichée au démarrage (« fiche », « encyclo », « ue ») — modifiable
# via fiche_gui.py --vue <nom> (utilisé par le panneau Ziskbit).
VUE_INITIALE = "fiche"


def parser_fiche_json(texte):
    """Parse et normalise un JSON de fiche.

    Retourne ``(data, changements)`` ; lève une exception si le JSON est
    invalide ou si la structure n’est pas une fiche.
    """
    from . import validation
    if not (texte or "").strip():
        raise ValueError("JSON vide.")
    d = json.loads(texte)
    if not isinstance(d, dict):
        raise ValueError("Le JSON doit être un objet (dictionnaire).")
    d, changements, _ = validation.normaliser_fiche(d)
    return d, changements


def _journal_extraction(msg: str):
    """Journal discret des extractions (diagnostic, hors interface)."""
    try:
        from datetime import datetime
        base = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
            "Fiches-Revision")
        os.makedirs(base, exist_ok=True)
        with open(os.path.join(base, "journal_extraction.log"), "a",
                  encoding="utf-8") as f:
            f.write(f"[{datetime.now():%H:%M:%S}] {msg}\n")
    except Exception:
        pass


def _ues():
    try:
        return list(parametres.ues())
    except Exception:
        return ["Général"]


def generer_docx(data: dict, sortie: str) -> tuple[str, str]:
    """Génère le .docx (comme l'appli Tk : generateur_docx + mémoire).

    Retourne (chemin_final, messages_mémoire). Réessaie sous « (2).docx »
    si le fichier est ouvert dans Word. Lève une exception en dernier recours.
    """
    import io
    from contextlib import redirect_stdout
    try:
        import generateur_docx
        essai, n = sortie, 1
        while True:
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    generateur_docx.generate(data, essai, None)
                return essai, buf.getvalue().strip()
            except PermissionError:
                n += 1
                racine, ext = os.path.splitext(sortie)
                essai = f"{racine} ({n}){ext}"
    except PermissionError:
        raise
    except Exception as ex:
        raise RuntimeError(str(ex)) from ex


def _dossier_fiches():
    try:
        return parametres.dossier_fiches()
    except Exception:
        return os.getcwd()


def main(page: ft.Page):
    theme.appliquer_theme(page)
    page.title = (icones.titre_fenetre() if icones
                  else "Fiches-Révision")
    page.padding = 0
    try:
        page.window.width = 1440
        page.window.height = 900
        page.window.min_width = 760
        page.window.min_height = 620
    except Exception:
        pass

    etat = {"data": {"titre": "", "sous_titre": "", "ue": "", "meta": {},
                     "recto": [], "verso": []},
            "chemin_json": None}

    # ------------------------------------------------------------ aperçu
    panneau_apercu = ft.Column(
        expand=True, scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    def synchroniser():
        """Recopie les champs du formulaire dans la fiche en mémoire."""
        d = etat["data"]
        d["titre"] = f_titre.value or ""
        d["sous_titre"] = f_sous_titre.value or ""
        d["ue"] = f_ue.value or ""
        if (f_numero.value or "").strip():
            d.setdefault("meta", {})["N° CM / Séance"] = f_numero.value.strip()
        elif d.get("meta"):
            d["meta"].pop("N° CM / Séance", None)

    def synchroniser_formulaire(champ=None):
        """Recopie la fiche dans le formulaire après une édition de l’aperçu."""
        d = etat["data"]
        f_titre.value = d.get("titre") or ""
        f_sous_titre.value = d.get("sous_titre") or ""
        ue = d.get("ue") or ""
        if champ == "ue" and ue and ue not in _ues():
            f_ue.options = [ft.dropdown.Option(u) for u in _ues() + [ue]]
        f_ue.value = ue
        f_numero.value = (d.get("meta") or {}).get("N° CM / Séance", "")

    def rafraichir(_=None):
        synchroniser()
        d = etat["data"]
        if not d.get("recto") and not d.get("verso") and not d.get("titre"):
            panneau_apercu.controls = [ft.Container(
                content=ft.Column([
                    ft.Icon(ft.Icons.DESKTOP_WINDOWS_OUTLINED, size=40,
                            color=theme.LIGNE),
                    ft.Text("Ton aperçu apparaîtra ici", size=14,
                            weight=ft.FontWeight.BOLD, color=theme.MUTED),
                    ft.Text("Ouvre une fiche depuis « Mes fiches » ou "
                            "extrais un document de cours pour la voir "
                            "mise en page, comme le .docx.",
                            size=12, color=theme.MUTED,
                            text_align=ft.TextAlign.CENTER),
                ], spacing=10, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    expand=True),
                expand=True, alignment=ft.Alignment.CENTER)]
        else:
            try:
                contenu_apercu = apercu.apercu_fiche(
                    d, on_edit=modification_apercu,
                    on_reorder=reordonner_apercu)
            except Exception as ex:
                _journal_extraction(f"ERREUR rendu aperçu : {ex}")
                contenu_apercu = ft.Container(
                    content=ft.Column([
                        ft.Text("L’aperçu ne peut pas être affiché.",
                                size=14, weight=ft.FontWeight.BOLD,
                                color=theme.DANGER),
                        ft.Text(
                            "La fiche est enregistrée. Réessaie de la rouvrir "
                            "ou vérifie sa structure.", size=12,
                            color=theme.MUTED),
                        ft.Text(str(ex), size=11, color=theme.MUTED,
                                selectable=True),
                    ], spacing=8),
                    padding=20)
            panneau_apercu.controls = [contenu_apercu]
        page.update()

    def statut(msg: str, erreur: bool = False):
        page.show_dialog(ft.SnackBar(ft.Text(msg),
                              bgcolor=ft.Colors.RED_700 if erreur else None))

    # --------------------------------------- sauvegarde auto + aperçu fluide
    # Chaque modification est écrite immédiatement dans le JSON de la
    # fiche (silencieusement) ; l'aperçu, plus coûteux à reconstruire, est
    # actualisé avec un léger délai pour rester fluide pendant la saisie.
    apercu_timer = {"t": None}

    def calculer_chemin():
        dossier = _dossier_fiches()
        os.makedirs(dossier, exist_ok=True)
        base = (etat["data"].get("titre") or "").strip()
        base = "".join(c if c.isalnum() or c in " -_" else "_"
                       for c in base).strip(" _")[:60] or "ma_fiche"
        return os.path.join(dossier, base + ".json")

    def ecrire_json(chemin=None, backup=False):
        """Écrit la fiche de façon atomique (fichier temporaire puis
        remplacement), pour éviter un JSON corrompu en cas de coupure.

        `backup=True` conserve toujours la version précédente dans `.bak` ;
        en écriture automatique, le backup est renouvelé au plus une fois
        par heure.
        """
        if chemin is None:
            chemin = etat["chemin_json"] or calculer_chemin()
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        if os.path.exists(chemin):
            ancienne = chemin + ".bak"
            age = time.time() - os.path.getmtime(chemin)
            if backup or not os.path.exists(ancienne) or age > 3600:
                try:
                    shutil.copy2(chemin, ancienne)
                except OSError:
                    pass
        temporaire = chemin + ".tmp"
        try:
            with open(temporaire, "w", encoding="utf-8") as f:
                json.dump(etat["data"], f, ensure_ascii=False, indent=2)
            os.replace(temporaire, chemin)
        except Exception:
            try:
                if os.path.exists(temporaire):
                    os.remove(temporaire)
            except OSError:
                pass
            raise
        etat["chemin_json"] = chemin
        return chemin

    def sauvegarde_auto():
        """Enregistrement automatique : statut discret, pas de snackbars."""
        d = etat["data"]
        if not (d.get("recto") or d.get("verso")) and not etat["chemin_json"]:
            return          # fiche jamais créée : ne pas écrire de vide
        try:
            ecrire_json()
            lbl_sauvegarde.value = "Enregistré ✓"
            lbl_sauvegarde.color = theme.MUTED
            _journal_extraction("sauvegarde auto : "
                                + os.path.basename(etat["chemin_json"]))
        except Exception as ex:
            lbl_sauvegarde.value = (
                "Enregistrement impossible : vérifie que le dossier des "
                "fiches est accessible")
            lbl_sauvegarde.color = theme.DANGER
            _journal_extraction(f"ERREUR sauvegarde auto : {ex}")

    def planifier_apercu():
        if apercu_timer["t"] is not None:
            apercu_timer["t"].cancel()
        t = threading.Timer(0.35, rafraichir)
        t.daemon = True
        apercu_timer["t"] = t
        t.start()

    def modification(_=None):
        """Appelé à chaque édition : synchro + sauvegarde auto + aperçu."""
        synchroniser()
        sauvegarde_auto()
        planifier_apercu()

    def modification_apercu(champ=None):
        """Sauvegarde une édition de l’aperçu sans le reconstruire.

        Le champ modifié contient déjà la nouvelle valeur : reconstruire la
        feuille à chaque frappe ferait perdre le focus. Le formulaire et
        l'éditeur latéral sont synchronisés depuis les données de la fiche.
        """
        if champ is None:
            champ = ("ue" if (etat["data"].get("ue") or "")
                     != (f_ue.value or "") else None)
        synchroniser_formulaire(champ)
        sauvegarde_auto()
        ed.rebuild()
        page.update()

    def reordonner_apercu():
        """Sauvegarde un réordonnancement puis reconstruit l’aperçu."""
        modification_apercu()
        rafraichir()

    # ---------------------------------------------------------- formulaire
    f_titre = ft.TextField(label="Titre", expand=True, on_change=modification)
    f_sous_titre = ft.TextField(label="Sous-titre", expand=True,
                                on_change=modification)
    f_numero = ft.TextField(label="N° CM / Séance", width=180,
                            on_change=modification)
    f_ue = ft.Dropdown(label="UE",
                       options=[ft.dropdown.Option(u) for u in _ues()],
                       value=("Général" if "Général" in _ues() else ""), width=280,
                       on_select=modification)

    # ---------------------------------------------------------- documents
    docs = {"chemins": []}
    lbl_docs = ft.Text("Aucun document", size=12, color=theme.MUTED)
    galerie = ft.Row(spacing=10, scroll=ft.ScrollMode.AUTO, height=225,
                     visible=False)
    cases_extraction = {c: ft.Checkbox(label=c[0].upper() + c[1:],
                                       value=True)
                        for c in ("notions", "définitions", "théories",
                                  "auteurs", "courants")}
    lbl_travail = ft.Text("", size=12, color=theme.MUTED, visible=False,
                          expand=True)
    barre = ft.ProgressBar(color=theme.hexc(theme.ACCENT), visible=False)

    picker_docs = ft.FilePicker()

    def maj_lbl_docs():
        chemins = docs["chemins"]
        n = len(chemins)
        if not n:
            lbl_docs.value = "Aucun document"
            return
        lbl_docs.value = (f"{n} document(s) : "
                          + ", ".join(os.path.basename(p) for p in chemins[:3])
                          + ("…" if n > 3 else ""))

    def docs_resultat(e):
        if e.files:
            # En mode web, FilePickerFile.path peut être None : on ne garde
            # que les fichiers avec un chemin exploitable.
            fichiers = [f for f in e.files if getattr(f, "path", None)]
            if not fichiers:
                statut("Ces fichiers n’ont pas de chemin exploitable dans ce "
                       "mode d’ouverture.", erreur=True)
                return
            chemins = [f.path for f in fichiers]
            if len(chemins) > 4:
                chemins = chemins[:4]
                statut("Tu peux charger jusqu’à 4 documents : les 4 premiers "
                       "ont été gardés.", erreur=True)
            docs["chemins"] = chemins
            _journal_extraction(
                "documents choisis : "
                + ", ".join(docs["chemins"]))
            maj_lbl_docs()
            rafraichir()
            lancer_vignettes()

    picker_docs.on_result = docs_resultat
    page.services.append(picker_docs)

    def choisir_documents(_=None):
        """Ouvre le sélecteur de documents, aussi depuis le badge Extraction.

        `pick_files` est asynchrone dans Flet 1.x : il doit être awaité dans
        une tâche de la page, sinon il ne s'ouvre jamais.
        """
        async def ouvrir():
            await picker_docs.pick_files(
                dialog_title="Choisir des documents de cours",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["pdf", "docx", "doc", "one", "txt", "md"],
                allow_multiple=True)
        page.run_task(ouvrir)

    def ouvrir_document(chemin):
        """Ouvre le document avec l'application par défaut (consultation)."""
        def travail():
            try:
                os.startfile(chemin)
            except Exception as ex:
                statut(f"Ouverture impossible : {ex}", erreur=True)
        threading.Thread(target=travail, daemon=True).start()

    def supprimer_document(chemin):
        """Supprime le fichier source et retire sa miniature de la galerie."""
        page.pop_dialog()
        nom = os.path.basename(chemin)
        try:
            os.remove(chemin)
        except FileNotFoundError:
            pass
        except OSError as ex:
            statut(f"Suppression impossible : {ex}", erreur=True)
            return
        cible = os.path.normcase(os.path.abspath(chemin))
        docs["chemins"] = [
            p for p in docs["chemins"]
            if os.path.normcase(os.path.abspath(p)) != cible]
        maj_lbl_docs()
        lancer_vignettes()
        statut(f"Document « {nom} » supprimé.")

    def demander_suppression_document(chemin):
        nom = os.path.basename(chemin)
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Supprimer « {nom} » ?"),
            content=ft.Text(
                "Le fichier source sera supprimé. La fiche JSON et le DOCX "
                "généré seront conservés.", width=460),
            actions=[
                ft.TextButton("Annuler",
                              on_click=lambda e: page.pop_dialog()),
                ft.FilledButton(
                    "Supprimer", bgcolor=ft.Colors.RED_700,
                    on_click=lambda e, p=chemin: supprimer_document(p)),
            ])
        page.show_dialog(dlg)

    def carte_vignette(chemin, png):
        """Miniature nommée d'un document ; double-clic pour l'ouvrir."""
        nom = os.path.basename(chemin)
        if png:
            image = ft.Image(src=png, width=124, height=155,
                             fit=ft.BoxFit.CONTAIN, border_radius=8)
        else:
            image = ft.Container(
                content=ft.Icon(ft.Icons.DESCRIPTION_OUTLINED, size=48,
                                color=theme.MUTED),
                width=124, height=155, alignment=ft.Alignment.CENTER,
                bgcolor=theme.PANEL, border_radius=8)
        return ft.GestureDetector(
            content=ft.Container(
                content=ft.Column([
                    image,
                    ft.Row([
                        ft.Text(nom, size=12, expand=True,
                                text_align=ft.TextAlign.CENTER,
                                max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINED, icon_size=18,
                            tooltip="Supprimer le document",
                            icon_color=theme.DANGER,
                            on_click=lambda e, p=chemin:
                            demander_suppression_document(p)),
                    ], spacing=0),
                ], spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                width=150, padding=6, bgcolor=theme.PANEL_HAUT,
                border_radius=12, border=theme.bordure(1, theme.LIGNE)),
            tooltip="Double-clic pour ouvrir et consulter",
            on_double_tap=lambda e, p=chemin: ouvrir_document(p))

    def lancer_vignettes():
        galerie.controls = []
        galerie.visible = bool(docs["chemins"])
        page.update()
        if docs["chemins"]:
            threading.Thread(target=vignettes_travail, daemon=True).start()

    def vignettes_travail():
        from . import vignettes as module_vignettes
        for chemin in docs["chemins"]:
            try:
                png = module_vignettes.png_apercu(chemin)
            except Exception:
                png = None
            galerie.controls.append(carte_vignette(chemin, png))
            page.update()
        page.update()

    def extraire_travail():
        from . import extraction
        _journal_extraction(
            f"extraction de {len(docs['chemins'])} document(s)")
        try:
            def progression(msg):
                lbl_travail.value = msg
                page.update()
            texte = extraction.extraire_texte(docs["chemins"], progression)
            _journal_extraction(f"texte extrait : {len(texte)} caractères")
            cases = {"notions": cases_extraction["notions"].value,
                     "definitions": cases_extraction["définitions"].value,
                     "theories": cases_extraction["théories"].value,
                     "auteurs": cases_extraction["auteurs"].value,
                     "courants": cases_extraction["courants"].value}
            premier = os.path.basename(docs["chemins"][0])
            res = extraction.analyser_en_sections(texte, premier, cases,
                                                  progression)
            champs = {"titre": f_titre.value, "sous_titre": f_sous_titre.value,
                      "numero": f_numero.value, "ue": f_ue.value,
                      "premier_document": docs["chemins"][0]}
            decouverts = extraction.remplir_fiche(etat["data"], res, champs)
            # en-tête auto : ne remplit que les champs vides
            en = res.get("en_tete") or {}
            if en.get("numero") and not (f_numero.value or "").strip():
                f_numero.value = f"CM {en['numero']}"
            if en.get("ue") and (f_ue.value or "").strip() in ("", "Général"):
                if en["ue"] not in _ues():
                    f_ue.options = [ft.dropdown.Option(u) for u in
                                    _ues() + [en["ue"]]]
                f_ue.value = en["ue"]
            if en.get("titre") and not (f_titre.value or "").strip():
                f_titre.value = en["titre"]
            if en.get("sous_titre") and not (f_sous_titre.value or "").strip():
                f_sous_titre.value = en["sous_titre"]
            if not (f_titre.value or "").strip():
                f_titre.value = os.path.splitext(premier)[0]
            journal = res["journal"]
            if decouverts:
                journal += " — détecté : " + ", ".join(decouverts)
            if len(texte.strip()) < 50:
                journal = ("Aucun texte exploitable : si le PDF est scanné "
                           "ou protégé, convertis-le en PDF avec texte ou "
                           "en Word, puis réessaie. " + journal)
            _journal_extraction(
                f"sections créées : {len(res['recto']) + len(res['verso'])}")
            lbl_travail.value = journal
            lbl_travail.visible = True
            barre.visible = False
            ed.rebuild()
            rafraichir()
            sauvegarde_auto()   # la fiche extraite est enregistrée
        except Exception as ex:
            _journal_extraction(f"ERREUR extraction : {ex}")
            lbl_travail.value = f"Erreur d'extraction : {ex}"
            lbl_travail.visible = True
            page.update()
        finally:
            btn_extraire.disabled = False
            barre.visible = False
            page.update()

    def extraire(_=None):
        if not docs["chemins"]:
            page.show_dialog(ft.SnackBar(ft.Text(
                "Choisissez d'abord un ou plusieurs documents de cours "
                "(PDF, Word, OneNote, texte).")))
            return
        btn_extraire.disabled = True
        barre.visible = True
        lbl_travail.visible = True
        lbl_travail.value = ("Extraction en cours… les PDF scannés peuvent "
                             "prendre du temps (OCR page par page).")
        page.update()
        threading.Thread(target=extraire_travail, daemon=True).start()

    btn_extraire = ft.FilledButton(
        "Extraire et remplir la fiche", icon=ft.Icons.AUTO_AWESOME,
        style=theme.style_bouton_primaire(), expand=True, on_click=extraire)

    carte_docs = ft.Container(
        content=ft.Column([
            ft.Text("Documents de cours", size=14,
                    weight=ft.FontWeight.BOLD),
            lbl_docs,
            galerie,
            ft.Row([
                cases_extraction["notions"],
                cases_extraction["définitions"],
                cases_extraction["théories"],
            ], spacing=10),
            ft.Row([
                cases_extraction["auteurs"],
                cases_extraction["courants"],
            ], spacing=10),
            ft.Row([ft.FilledTonalButton(
                "Choisir des documents…", icon=ft.Icons.UPLOAD_FILE,
                style=theme.style_bouton_contour(), expand=True,
                action=ft.PickFiles(
                    picker_docs,
                    dialog_title="Choisir des documents de cours",
                    file_type=ft.FilePickerFileType.CUSTOM,
                    allowed_extensions=["pdf", "docx", "doc", "one", "txt", "md"],
                    allow_multiple=True))]),
            ft.Row([btn_extraire]),
            barre,
            lbl_travail,
        ], spacing=10),
        bgcolor=theme.PANEL, border_radius=theme.RAYON_CARTE,
        border=theme.bordure(1, theme.LIGNE), padding=18,
        shadow=theme.OMBRE_CARTE_SOMBRE)

    # ------------------------------------------------------- fiches
    # Le JSON est un détail technique : l'utilisateur ne le voit jamais.
    # « Mes fiches » liste les fiches générées ; l'enregistrement et la
    # génération écrivent le JSON automatiquement, en silence.

    def charger_chemin(chemin):
        try:
            with open(chemin, encoding="utf-8") as f:
                d = json.load(f)
        except Exception as ex:
            statut(f"Lecture impossible : {ex}", erreur=True)
            return
        from . import validation
        if not isinstance(d, dict) \
                or not isinstance(d.get("recto", []), list) \
                or not isinstance(d.get("verso", []), list):
            statut("Fiche illisible : structure JSON inattendue. Vérifie "
                   "que le fichier est bien une fiche générée.",
                   erreur=True)
            return
        d, changements, avertissements = validation.normaliser_fiche(d)
        if avertissements:
            _journal_extraction("migration fiche : "
                                + " | ".join(avertissements))
        etat["data"] = d
        etat["chemin_json"] = chemin
        f_titre.value = d.get("titre", "")
        f_sous_titre.value = d.get("sous_titre", "")
        f_numero.value = (d.get("meta") or {}).get("N° CM / Séance", "")
        if d.get("ue"):
            f_ue.value = d["ue"]
        ed.rebuild()
        rafraichir()
        if changements:
            try:
                ecrire_json()   # persiste la migration de la fiche
            except Exception as ex:
                _journal_extraction(f"ERREUR migration fiche : {ex}")
        statut(f"Fiche chargée : {os.path.basename(chemin)}"
               + (" (migrée)" if changements else ""))

    def liste_fiches():
        """Fiches du dossier de sortie : (nom_docx, chemin_json)."""
        dossier = _dossier_fiches()
        try:
            fichiers = [f for f in os.listdir(dossier)
                        if f.lower().endswith(".docx")]
        except OSError:
            return []
        fiches = []
        for f in fichiers:
            base = os.path.splitext(f)[0]
            js = os.path.join(dossier, base + ".json")
            fiches.append((f, js if os.path.exists(js) else None,
                           os.path.getmtime(os.path.join(dossier, f))))
        fiches.sort(key=lambda t: -t[2])
        return fiches

    zone_json = {}
    picker_json = ft.FilePicker()

    def json_resultat(e):
        if e.files and zone_json.get("champ") is not None:
            chemin = e.files[0].path
            try:
                with open(chemin, encoding="utf-8") as f:
                    zone_json["champ"].value = f.read()
                page.update()
                statut(f"JSON chargé : {os.path.basename(chemin)} — "
                       "applique pour l’intégrer à la fiche.")
            except Exception as ex:
                statut(f"Lecture impossible : {ex}", erreur=True)

    picker_json.on_result = json_resultat
    page.services.append(picker_json)

    def ouvrir_json_avance(_=None):
        """Édite le JSON brut de la fiche (réplique de l’onglet avancé)."""
        f_json = ft.TextField(
            value=json.dumps(etat["data"], ensure_ascii=False, indent=2),
            multiline=True, min_lines=16, max_lines=24, expand=True,
            text_size=12)
        zone_json["champ"] = f_json

        def appliquer(_=None):
            try:
                d, changements = parser_fiche_json(f_json.value)
            except Exception as ex:
                statut(f"JSON invalide : {ex}", erreur=True)
                return
            etat["data"] = d
            etat["chemin_json"] = None
            synchroniser_formulaire()
            ed.rebuild()
            rafraichir()
            page.pop_dialog()
            statut("JSON appliqué à la fiche."
                   + (" (migrée)" if changements else ""))

        def recharger(_=None):
            f_json.value = json.dumps(etat["data"], ensure_ascii=False,
                                      indent=2)
            page.update()

        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("JSON (avancé)", size=18,
                          weight=ft.FontWeight.BOLD),
            content=ft.Column([
                ft.Text("Contenu de la fiche (JSON, éditable)", size=12,
                        color=theme.MUTED),
                f_json,
            ], spacing=8, width=760, height=560),
            actions=[
                ft.TextButton("Fermer",
                              on_click=lambda e: page.pop_dialog()),
                ft.TextButton("Charger un fichier JSON…",
                              icon=ft.Icons.FOLDER_OPEN,
                              on_click=lambda e: picker_json.pick_files(
                                  dialog_title="Charger un fichier JSON",
                                  file_type=ft.FilePickerFileType.CUSTOM,
                                  allowed_extensions=["json"])),
                ft.TextButton("Recharger depuis le formulaire",
                              on_click=recharger),
                ft.FilledButton("Appliquer ce JSON à la fiche",
                                on_click=appliquer),
            ])
        page.show_dialog(dlg)
        page.update()
        return dlg

    def ouvrir_mes_fiches(_=None):
        fiches = liste_fiches()
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Mes fiches"),
            actions=[ft.TextButton(
                "Fermer", on_click=lambda e: fermer_dialogue(dlg))])

        def fabrique_clic(js):
            def clic(e):
                page.pop_dialog()
                if js:
                    charger_chemin(js)
                else:
                    statut("Source de cette fiche introuvable.",
                           erreur=True)
            return clic

        def fabrique_suppression(nom, js):
            """Bouton corbeille : suppression de la fiche, avec le choix
            de supprimer ou non les entrées du glossaire qui lui sont
            liées."""
            def clic(e):
                noms_memoire = [nom] + ([os.path.basename(js)] if js else [])
                liees = 0
                try:
                    import memoire
                    liees = len(memoire.entrees_liees_fiche(noms_memoire))
                except Exception:
                    pass
                msg = ("Le .docx et sa source seront supprimés du dossier.")
                if liees:
                    msg += (f"\n\n{liees} entrée(s) du glossaire sont liées "
                            "à cette fiche : veux-tu les supprimer aussi, "
                            "ou les garder dans ton Encyclo ?")
                else:
                    msg += "\n\nAucune entrée du glossaire n'y est liée."
                dlg_conf = ft.AlertDialog(
                    modal=True,
                    title=ft.Text(
                        f"Supprimer « {os.path.splitext(nom)[0]} » ?"),
                    content=ft.Container(
                        content=ft.Text(msg, size=13), width=480),
                    actions=[
                        ft.TextButton(
                            "Annuler",
                            on_click=lambda e: page.pop_dialog()),
                        ft.FilledTonalButton(
                            "Garder le glossaire",
                            on_click=lambda e: supprimer_fiche_fichiers(
                                nom, js, noms_memoire, False)),
                        ft.FilledButton(
                            "Supprimer aussi les entrées",
                            bgcolor=ft.Colors.RED_700,
                            on_click=lambda e: supprimer_fiche_fichiers(
                                nom, js, noms_memoire, True)),
                    ])
                page.show_dialog(dlg_conf)
            return clic

        def supprimer_fiche_fichiers(nom, js, noms_memoire, avec_glossaire):
            page.pop_dialog()          # ferme la confirmation
            page.pop_dialog()          # ferme « Mes fiches »
            try:
                import memoire
                liees, suppr = memoire.supprimer_fiche(
                    noms_memoire, avec_glossaire)
            except Exception as ex:
                liees, suppr = 0, 0
                statut(f"Mémoire non mise à jour : {ex}", erreur=True)
            dossier = _dossier_fiches()
            for chemin in (os.path.join(dossier, nom), js):
                if chemin and os.path.exists(chemin):
                    try:
                        os.remove(chemin)
                    except OSError as ex:
                        statut(f"Suppression impossible : {ex}", erreur=True)
            notifier_changement()
            msg = f"Fiche « {os.path.splitext(nom)[0]} » supprimée."
            if avec_glossaire and suppr:
                msg += f" {suppr} entrée(s) du glossaire supprimée(s)."
            elif liees:
                msg += f" {liees} entrée(s) du glossaire conservée(s)."
            statut(msg)
            ouvrir_mes_fiches()      # la liste se rafraîchit

        tuiles = [
            ft.ListTile(
                leading=ft.Icon(ft.Icons.DESCRIPTION_OUTLINED),
                title=ft.Text(os.path.splitext(nom)[0], size=13),
                subtitle=ft.Text(
                    "prête à modifier" if js else "source absente",
                    size=11, color=theme.MUTED),
                trailing=ft.IconButton(
                    icon=ft.Icons.DELETE_OUTLINED,
                    tooltip="Supprimer cette fiche",
                    icon_color=theme.DANGER,
                    on_click=fabrique_suppression(nom, js)),
                on_click=fabrique_clic(js))
            for nom, js, _mt in fiches]
        dlg.content = ft.Column(
            tuiles or [ft.Text(
                "Aucune fiche pour le moment — extrais un document de "
                "cours puis génère ta première fiche.",
                size=12, color=theme.MUTED)],
            scroll=ft.ScrollMode.AUTO, width=520, height=360, spacing=2)
        page.show_dialog(dlg)

    def fermer_dialogue(dlg):
        page.pop_dialog()

    def scan_toutes_fiches(progression):
        """Scanne toutes les fiches enregistrées (bouton de l'Encyclo).

        Retourne les stats du scanner ; lève une exception si aucune
        fiche n'a de source JSON exploitable.
        """
        from scanner_wikipedia import scanner_fiches
        fiches = []
        for nom, js, _mt in liste_fiches():
            if not js:
                continue
            try:
                with open(js, encoding="utf-8") as f:
                    fiches.append((os.path.basename(js), json.load(f)))
            except Exception:
                continue
        if not fiches:
            raise RuntimeError(
                "Aucune fiche enregistrée à scanner — génère d'abord "
                "une fiche avec « Générer le .docx ».")
        return scanner_fiches(fiches, progression)

    def enregistrer(discret=False, _=None):
        """Écrit la fiche dans le dossier des fiches, sans rien demander.
        Le JSON est créé automatiquement derrière le .docx."""
        rafraichir()
        chemin = ecrire_json(calculer_chemin(), backup=True)
        if not discret:
            statut("Fiche enregistrée dans tes fiches : "
                   + os.path.splitext(os.path.basename(chemin))[0])

    # générer le .docx (réutilise generateur_docx + memoire, comme l'appli Tk)
    def generer_travail(sortie, avec_pdf=False):
        try:
            essai, messages = generer_docx(etat["data"], sortie)
            message = f"Fiche générée : {os.path.basename(essai)}"
            if avec_pdf:
                from export_pdf import exporter_pdf
                chemin_pdf = exporter_pdf(essai)
                message += f" — PDF : {os.path.basename(chemin_pdf)}"
            if messages:
                message += f" — {messages}"
            page.show_dialog(ft.SnackBar(ft.Text(message)))
            notifier_changement()   # la mémoire a été enrichie
        except Exception as ex:
            page.show_dialog(ft.SnackBar(ft.Text(
                f"Erreur de génération/export : {ex}"),
                bgcolor=ft.Colors.RED_700))
        page.update()

    def generer(_=None, avec_pdf=False):
        rafraichir()
        enregistrer(discret=True)   # le JSON est écrit automatiquement
        base = os.path.basename(etat["chemin_json"]).rsplit(".", 1)[0]
        sortie = os.path.join(_dossier_fiches(), base + ".docx")
        threading.Thread(target=generer_travail, args=(sortie, avec_pdf),
                         daemon=True).start()

    def mettre_en_page(_=None):
        """Applique le preset A4 paysage / 2 A5 et régénère le DOCX."""
        if not (etat["data"].get("recto") or etat["data"].get("verso")):
            statut("Rien à mettre en page : ouvre ou extrais d’abord une fiche.",
                   erreur=True)
            return
        from generateur_docx import MISE_EN_PAGE_DEFAUT
        etat["data"]["mise_en_page"] = dict(MISE_EN_PAGE_DEFAUT)
        statut("Mise en page : A4 paysage · 2 A5 · tableaux non coupés.")
        generer()

    # --------------------------------------------- éditeur de sections
    from . import editeur
    ed = editeur.EditeurSections(
        get_data=lambda: etat["data"],
        on_contenu=modification,
        on_structure=modification,
        page=page, notifier=statut)

    def ajouter_section(face):
        ed.ajouter(face)
        rafraichir()

    carte_sections = ft.Container(
        content=ft.Column([
            ft.Row([
                ft.Text("Sections de la fiche", weight=ft.FontWeight.BOLD),
                ft.TextButton(
                    "＋ Recto", style=theme.style_bouton_texte(),
                    on_click=lambda e: ajouter_section("recto")),
                ft.TextButton(
                    "＋ Verso", style=theme.style_bouton_texte(),
                    on_click=lambda e: ajouter_section("verso")),
            ], spacing=4),
            ed.construire(),
        ], spacing=8),
        bgcolor=theme.PANEL, border_radius=theme.RAYON_CARTE,
        border=theme.bordure(1, theme.LIGNE), padding=18,
        shadow=theme.OMBRE_CARTE_SOMBRE)

    # ------------------------------------- complétion Wikipédia (partagée)
    def completer_wiki_travail():
        from completion_wikipedia import completer
        try:
            barre.visible = True
            lbl_travail.visible = True
            lbl_travail.value = "Complétion Wikipédia…"
            page.update()

            def progression(msg):
                lbl_travail.value = msg
                page.update()
            completes, introuvables, sources = completer(
                etat["data"], progression, avec_sources=True)
            ed.rebuild()
            rafraichir()
            sauvegarde_auto()   # les définitions complétées sont enregistrées
            notifier_changement()   # définitions injectées dans l'Encyclo
            msg = (f"Complétion : {completes} entrées — "
                   f"Encyclo : {sources['encyclo']}, "
                   f"Wikipédia : {sources['wikipedia']}.")
            if introuvables:
                msg += (" Introuvables : "
                        + ", ".join(introuvables[:8])
                        + ("…" if len(introuvables) > 8 else "") + ".")
            if sources.get("reseau"):
                msg += (f" Wikipédia injoignable pour {sources['reseau']} "
                        "terme(s) : vérifie ta connexion Internet.")
            lbl_travail.value = msg
        except Exception as ex:
            lbl_travail.value = f"Erreur Wikipédia : {ex}"
        finally:
            barre.visible = False
            page.update()

    def completer_wiki(_=None):
        if not (etat["data"].get("recto") or etat["data"].get("verso")):
            page.show_dialog(ft.SnackBar(ft.Text(
                "Rien à compléter : la fiche est vide.")))
            return
        threading.Thread(target=completer_wiki_travail, daemon=True).start()

    # ---------------------- scan Wikipédia des définitions/explications
    # Scanne TOUT le contenu fourni de la fiche et produit de la data
    # dans l'Encyclo (contrairement à « Compléter », qui ne remplit
    # que les cases vides). Les fiches ne sont pas modifiées.
    def scanner_travail():
        from scanner_wikipedia import scanner_fiches, message_stats
        try:
            barre.visible = True
            lbl_travail.visible = True
            lbl_travail.value = ("Scan Wikipédia des définitions et "
                                 "explications…")
            page.update()

            def progression(msg):
                lbl_travail.value = msg
                page.update()
            nom = os.path.basename(etat["chemin_json"] or "") or \
                (etat["data"].get("titre") or "fiche")
            stats = scanner_fiches([(nom, etat["data"])], progression)
            notifier_changement()   # data produite dans l'Encyclo
            lbl_travail.value = message_stats(stats)
        except Exception as ex:
            lbl_travail.value = f"Erreur de scan : {ex}"
        finally:
            barre.visible = False
            page.update()

    def scanner(_=None):
        if not (etat["data"].get("recto") or etat["data"].get("verso")):
            page.show_dialog(ft.SnackBar(ft.Text(
                "Rien à scanner : la fiche est vide.")))
            return
        threading.Thread(target=scanner_travail, daemon=True).start()

    lbl_sauvegarde = ft.Text("", size=11, color=theme.MUTED)

    carte_form = ft.Container(
        content=ft.Column([
            ft.Text("Fiche", size=18, weight=ft.FontWeight.BOLD),
            carte_docs,
            ft.Container(
                content=ft.Column([
                    f_titre, ft.Row([f_sous_titre, f_numero]),
                    f_ue,
                ], spacing=12)),
            carte_sections,
        ], spacing=12, scroll=ft.ScrollMode.AUTO),
        bgcolor=theme.PANEL, border_radius=theme.RAYON_CARTE,
        border=theme.bordure(1, theme.LIGNE), padding=18,
        shadow=theme.OMBRE_CARTE_SOMBRE)

    # ------------------------------------------------------------ layout
    # ------------------------------------------------------- vue Encyclo
    # Synchro entre les vues : toute modification de la mémoire (glossaire,
    # UE, génération, complétion Wikipédia…) est répercutée sur les trois
    # vues, sans jamais écraser la fiche en cours d'édition.
    raf = {}

    def maj_ues_fiche():
        try:
            f_ue.options = [ft.dropdown.Option(u) for u in _ues()]
            page.update()
        except Exception:
            pass

    def notifier_changement():
        for fn in raf.values():
            try:
                fn()
            except Exception:
                pass
        maj_ues_fiche()

    from . import encyclo as module_encyclo
    vue_encyclo, raf_encyclo = module_encyclo.construire(
        page, get_ue=lambda: f_ue.value, notifier=statut,
        sur_changement=lambda: notifier_changement(),
        scan_toutes=scan_toutes_fiches,
        sur_navigation=lambda nom: basculer_vue(nom))
    raf["encyclo"] = raf_encyclo
    # l'aperçu est présenté comme une feuille de papier posée sur le bureau
    feuille = ft.Container(
        content=panneau_apercu,
        bgcolor=theme.CARTE, border_radius=theme.RAYON_CARTE, padding=24,
        border=theme.bordure(1, theme.LIGNE),
        shadow=theme.OMBRE_PAPIER_SOMBRE, expand=True)

    barre_apercu = ft.Row([
        ft.Text("Aperçu Word", size=12, color=theme.MUTED),
        ft.OutlinedButton(
            "Enregistrer", icon=ft.Icons.SAVE,
            style=theme.style_bouton_contour(),
            on_click=lambda e: enregistrer()),
        ft.FilledTonalButton(
            "Mettre en page", icon=ft.Icons.AUTO_AWESOME,
            style=theme.style_bouton_secondaire(),
            on_click=mettre_en_page),
    ], spacing=8, wrap=False,
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
    def badge_fiche(_=None):
        """Badge « Fiche » : revient à la vue Fiche et surligne le formulaire.

        Le simple focus sur le titre ne donnait aucun retour visible ; le
        surlignage de la carte formulaire rend le clic explicite.
        """
        basculer_vue("fiche")
        page.run_task(f_titre.focus)
        carte_form.border = theme.bordure(2, theme.ACCENT)
        page.update()

        def clear_surlignage():
            try:
                carte_form.border = theme.bordure(1, theme.LIGNE)
                page.update()
            except Exception:
                pass

        threading.Timer(1.4, clear_surlignage).start()

    def badge_pdf(_=None):
        generer(avec_pdf=True)

    bandeau_fiche = logos.bandeau_section(
        "Fiche de révision",
        "Documents, extraction et aperçu fidèle au Word",
        badges=logos.BADGES_FICHE, etiquette="FICHE  ·  EXTRACTION  ·  EXPORT",
        page=page, animer=True,
        actions={
            "Fiche": badge_fiche,
            "Extraction": choisir_documents,
            "PDF": badge_pdf,
            "DOCX": generer,
            "Mes fiches": ouvrir_mes_fiches,
            "Réglages": lambda e:
                personnalisation.dialogue_personnalisation(
                    page, sur_enregistrement=rafraichir_titre),
            "Enregistrer": lambda e: enregistrer(),
            "Compléter": completer_wiki,
            "Scanner": scanner,
        },
        tooltips={
            "Fiche": "Modifier le titre et le contenu de la fiche",
            "Extraction": "Choisir des documents de cours à extraire",
            "PDF": "Générer le DOCX puis l’exporter en PDF",
            "DOCX": "Générer la fiche .docx",
            "Mes fiches": "Ouvrir, modifier ou supprimer une fiche",
            "Réglages": "Nom de l’application et icône",
            "Enregistrer": "Enregistrer la fiche en .docx et .json",
            "Compléter": "Cases vides : d’abord ton Encyclo, ensuite Wikipédia",
            "Scanner": "Scanner les définitions et explications de la fiche",
        })
    conteneur_fiche = ft.Container(
        content=ft.Column([
            bandeau_fiche,
            lbl_sauvegarde,
            ft.ResponsiveRow([
                ft.Container(content=carte_form,
                             col={"xs": 10, "md": 10, "lg": 4}),
                ft.Container(
                    content=ft.Column([barre_apercu, feuille],
                                      spacing=8, expand=True),
                    col={"xs": 10, "md": 10, "lg": 6}),
            ], columns=10, spacing=theme.ESPACEMENT_GRILLE,
               run_spacing=theme.ESPACEMENT_GRILLE, expand=True,
               vertical_alignment=ft.CrossAxisAlignment.START),
        ], spacing=theme.ESPACEMENT_GRILLE, expand=True,
           horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        padding=18, expand=True)
    conteneur_encyclo = ft.Container(
        content=vue_encyclo, padding=18, expand=True, visible=False)

    # ---------------------------------------------------------- vue UE
    from . import ues as module_ues
    vue_ues, raf_ues = module_ues.construire(
        page, get_ue_courante=lambda: f_ue.value, notifier=statut,
        sur_changement=lambda: notifier_changement())
    raf["ue"] = raf_ues
    conteneur_ues = ft.Container(
        content=vue_ues, padding=18, expand=True, visible=False)

    # sélecteur de vues dans l'en-tête
    vues = {"fiche": conteneur_fiche, "encyclo": conteneur_encyclo,
            "ue": conteneur_ues}
    rafraichisseurs = {"fiche": maj_ues_fiche, "encyclo": raf_encyclo,
                       "ue": raf_ues}
    boutons_vues = {}
    vue_courante = {"nom": "fiche"}

    def style_bouton_vue(active):
        return ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RAYON_BOUTON),
            bgcolor=(theme.ACCENT if active else theme.PANEL_HAUT),
            color=(theme.FOND if active else theme.TEXTE),
            padding=ft.Padding(18, 9, 18, 9),
            side=ft.BorderSide(
                1, theme.ACCENT if active else theme.LIGNE))

    def basculer_vue(nom):
        vue_courante["nom"] = nom
        for cle, conteneur in vues.items():
            conteneur.visible = cle == nom
        for cle, bouton in boutons_vues.items():
            bouton.style = style_bouton_vue(cle == nom)
        if nom == "fiche":
            # La vue peut avoir été masquée pendant l’extraction ou le
            # chargement : reconstruire l’aperçu à son retour à l’écran.
            maj_ues_fiche()
            rafraichir()
        elif nom in rafraichisseurs:
            rafraichisseurs[nom]()
        page.update()

    def bouton_vue(nom, label):
        b = ft.Button(
            label, style=style_bouton_vue(nom == vue_courante["nom"]),
            on_click=lambda e: basculer_vue(nom))
        boutons_vues[nom] = b
        return b

    # en-tête sombre inspirée du panneau de bureau
    lbl_titre_app = ft.Text(
        icones.nom_app() if icones else "Fiches-Révision",
        size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)

    def rafraichir_titre():
        lbl_titre_app.value = (icones.nom_app() if icones
                               else "Fiches-Révision")
        page.title = (icones.titre_fenetre() if icones
                      else "Fiches-Révision")
        page.update()

    entete = ft.Container(
        gradient=theme.dégradé_entete_app(),
        padding=ft.Padding(24, 14, 24, 14),
        content=ft.Row([
            ft.Column([
                lbl_titre_app,
                ft.Text("fiches de révision", size=11,
                        color="#FF9AA3B8"),
            ], spacing=1, expand=True),
            bouton_vue("fiche", "Fiche"),
            bouton_vue("encyclo", "Encyclo"),
            bouton_vue("ue", "UE"),
        ]))

    page.add(entete)
    page.add(ft.Column(list(vues.values()), expand=True, spacing=0))
    if VUE_INITIALE in vues:
        basculer_vue(VUE_INITIALE)
    rafraichir()
