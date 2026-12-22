# -*- coding: utf-8 -*-
"""
Éditeur de sections dans l'interface Flet : recto/verso, types
(liste / table / texte / attention), réordonnancement, suppression
d'une catégorie entière via la corbeille de sa tuile (confirmation).

Chaque catégorie (section) est éditable : titre (la tuile et l'aperçu
suivent la frappe), sous-titre, type, face, numéro, et **couleur du
bandeau** (pastilles de la palette ou code hexadécimal libre ; « Auto »
rend la couleur au code du numéro du modèle Word). La clé `couleur`
du JSON est respectée par l'aperçu Flet et par le .docx.

Principe :
  - l'éditeur possède la liste dans `data` (même modèle que le .docx) ;
  - l'édition d'un champ met à jour `data` et déclenche `on_contenu`
    (l'aperçu se met à jour, sans reconstruire les champs — le focus
    reste donc dans la zone de texte) ;
  - les opérations structurelles (ajout, suppression, déplacement,
    changement de type/face) reconstruisent la liste puis `on_structure`.
"""
import flet as ft

from . import theme

TYPES = ["liste", "table", "texte", "attention"]

# Palette de bandeaux proposée dans l'éditeur (codes du modèle Word).
# « Auto » = couleur déduite du numéro de section (generateur_docx).
PALETTE_SECTIONS = [
    ("Auto", None),
    ("Brun", "7B4A21"), ("Rouge", "C01E2D"), ("Vert", "2E7D32"),
    ("Bleu", "1F6FCB"), ("Violet", "711CA8"), ("Orange", "E86A17"),
    ("Gris", "6E6E6E"), ("Bleu nuit", "1F3A5F"),
]


# ------------------------------------------------------- conversions texte
def items_vers_texte(items) -> str:
    lignes = []
    for it in items or []:
        if isinstance(it, dict):
            t, d = it.get("terme", ""), it.get("detail", "")
            lignes.append(f"{t} : {d}" if d else str(t))
        else:
            lignes.append(str(it))
    return "\n".join(lignes)


def texte_vers_items(texte: str) -> list:
    items = []
    for ligne in (texte or "").splitlines():
        ligne = ligne.strip()
        if not ligne:
            continue
        if " : " in ligne:
            t, d = ligne.split(" : ", 1)
            items.append({"terme": t.strip(), "detail": d.strip()})
        else:
            items.append(ligne)
    return items


def table_vers_textes(sec: dict) -> tuple[str, str]:
    colonnes = " | ".join(str(c) for c in sec.get("colonnes", []))
    lignes = "\n".join(" | ".join(str(c) for c in l)
                       for l in sec.get("lignes", []))
    return colonnes, lignes


def textes_vers_table(colonnes: str, lignes: str) -> dict:
    def cellules(s):
        return [c.strip() for c in s.split(" | ")]
    return {
        "colonnes": cellules(colonnes) if colonnes.strip() else [],
        "lignes": [cellules(l) for l in lignes.splitlines() if l.strip()],
    }


def paragraphes_vers_texte(paras) -> str:
    return "\n\n".join(str(p) for p in paras or [])


def texte_vers_paragraphes(texte: str) -> list:
    return [p.strip() for p in (texte or "").split("\n\n") if p.strip()]


# ------------------------------------------------------------ éditeur
class EditeurSections:
    def __init__(self, get_data, on_contenu, on_structure, page=None,
                 notifier=None):
        self.get_data = get_data          # -> dict de fiche
        self.on_contenu = on_contenu      # champ édité (aperçu seul)
        self.on_structure = on_structure  # structure modifiée (rebuild)
        self.page = page                  # pour les dialogues Wikipédia
        self.notifier = notifier          # messages discret (statut)
        self.liste = ft.Column(spacing=8)
        self.ouverts = set()              # id() des sections dépliées
        self._data_id = None              # fiche courante (réinitialise)

    # ------------------------------------------------------- construction
    def construire(self) -> ft.Control:
        self.rebuild()
        return self.liste

    def rebuild(self):
        d = self.get_data()
        if id(d) != self._data_id:
            # nouvelle fiche chargée : plus rien n'est déplié
            self._data_id = id(d)
            self.ouverts.clear()
        self.liste.controls = []
        for face in ("recto", "verso"):
            secs = d.get(face, [])
            self.liste.controls.append(ft.Container(
                content=ft.Text(face.upper(), size=11,
                                weight=ft.FontWeight.BOLD,
                                color=theme.MUTED),
                padding=ft.Padding(0, 6, 0, 0)))
            if not secs:
                self.liste.controls.append(ft.Text("(aucune section)",
                                                   size=12,
                                                   color=theme.MUTED))
            for s in secs:
                self.liste.controls.append(self._tuile(s))

    def _tuile(self, sec: dict) -> ft.Control:
        numero = sec.get("numero")
        couleur = theme.hexc(theme.couleur_section(sec))
        titre = sec.get("titre") or "(sans titre)"
        lbl_titre_tuile = ft.Text(titre, size=13, expand=True)

        def maj_contenu(_=None):
            self.on_contenu()

        def maj_structure(_=None):
            self.on_structure()
            self.rebuild()

        def maj_titre(e):
            # le titre de la tuile suit la frappe, l'aperçu aussi
            sec["titre"] = e.control.value
            lbl_titre_tuile.value = e.control.value or "(sans titre)"
            self.on_contenu()

        f_titre = ft.TextField(value=titre if sec.get("titre") else "",
                               label="Titre de la catégorie", expand=True,
                               on_change=maj_titre)
        f_sous = ft.TextField(value=sec.get("sous_titre", ""),
                              label="Sous-titre", expand=True,
                              on_change=self._champ(sec, "sous_titre",
                                                    maj_contenu))
        f_type = ft.Dropdown(
            value=sec.get("type", "texte"),
            options=[ft.dropdown.Option(t) for t in TYPES], width=150,
            on_select=lambda e: self._changer_type(sec, e.control.value))
        f_face = ft.Dropdown(
            value=sec.get("face", "recto"),
            options=[ft.dropdown.Option("recto"), ft.dropdown.Option("verso")],
            width=130,
            on_select=lambda e: self._changer_face(sec, e.control.value))
        f_num = ft.Dropdown(
            value=str(numero) if numero else "",
            options=[ft.dropdown.Option(str(i)) for i in range(1, 9)],
            width=100,
            on_select=lambda e: self._changer_numero(sec, e.control.value))

        # couleur du bandeau : pastilles de la palette + code hexadécimal
        courant = (sec.get("couleur") or "").lstrip("#").upper()
        pastilles = []
        for nom, hexval in PALETTE_SECTIONS:
            actif = (hexval is None and not courant) or \
                (hexval is not None and courant == hexval)
            pastilles.append(ft.Container(
                content=ft.IconButton(
                    icon=(ft.Icons.AUTO_AWESOME if hexval is None
                          else ft.Icons.LENS),
                    icon_color=(theme.hexc(theme.MUTED) if hexval is None
                                else theme.hexc(hexval)),
                    icon_size=20,
                    tooltip=nom + (" (couleur du n°)" if hexval is None
                                   else ""),
                    on_click=lambda e, h=hexval:
                    self._changer_couleur(sec, h)),
                border=theme.bordure(2, theme.ACCENT) if actif else None,
                border_radius=6, padding=2))
        f_hex = ft.TextField(
            value=theme.couleur_section(sec), label="Hex", width=110,
            hint_text="ex. 7B4A21",
            on_change=self._champ_hex(sec))
        rangee_couleur = ft.Row(
            [ft.Text("Couleur du bandeau", size=12,
                     color=theme.MUTED)] + pastilles + [f_hex],
            spacing=4, wrap=True, run_spacing=4)

        corps = self._editeur_contenu(sec)

        def confirmer_suppression(e):
            """Corbeille de la tuile : supprime la catégorie ENTIÈRE
            (titre, couleur et contenu) après confirmation."""
            if self.page is None:
                self._supprimer(sec)
                return

            def supprimer(_e):
                self.page.pop_dialog()
                self._supprimer(sec)

            dlg = ft.AlertDialog(
                modal=True,
                title=ft.Text(f"Supprimer « {titre} » ?"),
                content=ft.Text(
                    "La catégorie entière et son contenu seront "
                    "supprimés de la fiche."),
                actions=[
                    ft.TextButton(
                        "Annuler",
                        on_click=lambda e: self.page.pop_dialog()),
                    ft.FilledButton(
                        "Supprimer", bgcolor=ft.Colors.RED_700,
                        on_click=supprimer),
                ])
            self.page.show_dialog(dlg)

        actions = ft.Row([
            ft.IconButton(icon=ft.Icons.ARROW_UPWARD, tooltip="Monter",
                          on_click=lambda e: self._deplacer(sec, -1)),
            ft.IconButton(icon=ft.Icons.ARROW_DOWNWARD, tooltip="Descendre",
                          on_click=lambda e: self._deplacer(sec, +1)),
        ], spacing=0)

        contenu = ft.Column([
            ft.Row([f_titre, f_sous], spacing=8),
            ft.Row([f_type, f_face, f_num], spacing=8),
            rangee_couleur,
            ft.Divider(height=1),
            corps,
            actions,
        ], spacing=8)
        return ft.Container(
            content=ft.ExpansionTile(
                title=ft.Row([
                    ft.Container(content=ft.Text(str(numero or "?"),
                                                 weight=ft.FontWeight.BOLD,
                                                 color=ft.Colors.WHITE,
                                                 size=12),
                                 bgcolor=couleur, border_radius=6,
                                 padding=ft.Padding(8, 2, 8, 2)),
                    lbl_titre_tuile,
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINED,
                        tooltip="Supprimer cette catégorie",
                        icon_color=theme.DANGER,
                        on_click=confirmer_suppression),
                ], spacing=8),
                subtitle=ft.Text(f"{sec.get('type', 'texte')} · "
                                 f"{sec.get('face', 'recto')}", size=11,
                                 color=theme.MUTED),
                expanded=id(sec) in self.ouverts,
                on_change=lambda e, sec=sec: self._sur_expansion(sec, e),
                controls=[contenu],
            ),
            bgcolor=theme.PANEL_HAUT, border_radius=8,
            border=theme.bordure(1, theme.LIGNE))

    def _editeur_table(self, sec):
        """Tableau ligne par ligne : chaque ligne a des cellules éditables
        et les boutons Encyclo / Wikipédia pour proposer une alternative,
        même si une définition existe déjà."""
        colonnes = sec.get("colonnes") or ["Terme", "Définition"]
        if len(colonnes) < 2:
            colonnes = colonnes + ["Définition"]
        sec["colonnes"] = colonnes
        lignes = sec.setdefault("lignes", [])
        for l in lignes:
            while len(l) < len(colonnes):
                l.append("")

        zone_lignes = ft.Column(spacing=6)
        selection = set()
        lbl_selection = ft.Text("", size=11, color=theme.MUTED)

        def maj_selection():
            lbl_selection.value = (
                f"{len(selection)} ligne(s) sélectionnée(s)"
                if selection else "")
            btn_suppr_sel.disabled = not selection

        def basculer(i, e):
            if e.control.value:
                selection.add(i)
            else:
                selection.discard(i)
            maj_selection()

        def tout_selectionner(_=None):
            if selection and len(selection) == len(sec["lignes"]):
                selection.clear()
            else:
                selection.update(range(len(sec["lignes"])))
            reconstruire()

        def supprimer_selection(_=None):
            if not selection:
                return
            for i in sorted(selection, reverse=True):
                if 0 <= i < len(sec["lignes"]):
                    del sec["lignes"][i]
            self._supprimer_si_vide(sec)
            selection.clear()
            self.on_structure()
            self.rebuild()

        btn_suppr_sel = ft.TextButton(
            "Supprimer la sélection", icon=ft.Icons.DELETE_OUTLINED,
            on_click=supprimer_selection)
        barre_selection = ft.Row([
            ft.TextButton("Tout sélectionner / rien",
                          on_click=tout_selectionner),
            btn_suppr_sel, lbl_selection,
        ], spacing=4, wrap=True, run_spacing=4)

        def maj_colonnes(e=None):
            cols = [c.strip() for c in f_colonnes.value.split(" | ")]
            sec["colonnes"] = cols or ["Terme", "Définition"]
            self.on_contenu()

        def maj_cell(i, j, valeur):
            sec["lignes"][i][j] = valeur
            self.on_contenu()

        def reconstruire():
            zone_lignes.controls = []
            for i, l in enumerate(sec["lignes"]):
                cellules = [ft.Checkbox(
                    value=i in selection,
                    on_change=lambda e, i=i: basculer(i, e))] + [
                    ft.TextField(
                        value=l[j] if j < len(l) else "",
                        label=sec["colonnes"][j], expand=True,
                        multiline=(j > 0), min_lines=1, max_lines=4,
                        on_change=lambda e, i=i, j=j:
                        maj_cell(i, j, e.control.value))
                    for j in range(len(sec["colonnes"]))]
                zone_lignes.controls.append(ft.Container(
                    content=ft.Row(
                        cellules + [
                            ft.IconButton(
                                icon=ft.Icons.MENU_BOOK,
                                tooltip="Définition de l'Encyclo",
                                on_click=lambda e, i=i:
                                self._encyclo_ligne(sec, i)),
                            ft.IconButton(
                                icon=ft.Icons.PUBLIC,
                                tooltip="Alternative Wikipédia",
                                on_click=lambda e, i=i:
                                self._wiki_ligne(sec, i)),
                            ft.IconButton(
                                icon=ft.Icons.DRIVE_FILE_MOVE_OUTLINED,
                                icon_size=18,
                                tooltip="Déplacer vers une autre catégorie",
                                on_click=lambda e, i=i:
                                self._deplacer_ligne_vers(sec, i)),
                            ft.IconButton(
                                icon=ft.Icons.DELETE_OUTLINED, icon_size=18,
                                tooltip="Supprimer la ligne",
                                on_click=lambda e, i=i:
                                self._supprimer_ligne(sec, i)),
                        ], spacing=4),
                    bgcolor=theme.PANEL_HAUT,
                    border_radius=8, padding=8))
            zone_lignes.controls.append(ft.TextButton(
                "＋ Ajouter une ligne",
                on_click=lambda e: self._ajouter_ligne(sec)))
            maj_selection()

        f_colonnes = ft.TextField(
            value=" | ".join(sec["colonnes"]),
            label="Colonnes (séparées par |)", expand=True,
            on_change=maj_colonnes)
        reconstruire()
        return ft.Column([f_colonnes, barre_selection, zone_lignes], spacing=8)

    def _ajouter_ligne(self, sec):
        sec["lignes"].append([""] * len(sec["colonnes"]))
        self.on_structure()
        self.rebuild()

    def _section_vide(self, sec):
        """True si la dernière entrée d'une catégorie a été retirée."""
        type_ = sec.get("type", "texte")
        if type_ == "table":
            return not sec.get("lignes")
        if type_ == "liste":
            return not sec.get("items")
        if type_ == "texte":
            return not sec.get("paragraphes")
        if type_ == "attention":
            return not (sec.get("texte") or "").strip()
        return False

    def _supprimer_si_vide(self, sec):
        """Retire une catégorie vidée, sans déclencher deux sauvegarde."""
        if not self._section_vide(sec):
            return False
        d = self.get_data()
        face = sec.get("face", "recto")
        if sec not in d.get(face, []):
            return False
        d[face].remove(sec)
        for f in ("recto", "verso"):
            for i, s in enumerate(d.get(f, []), 1):
                s["numero"] = i
        return True

    def _supprimer_ligne(self, sec, i):
        if 0 <= i < len(sec["lignes"]):
            del sec["lignes"][i]
        self._supprimer_si_vide(sec)
        self.on_structure()
        self.rebuild()

    def _deplacer_ligne_vers(self, sec, i):
        """Déplace une ligne de tableau vers une autre catégorie.

        Ouvre une liste des autres sections de type tableau (recto et
        verso) ; la ligne est ajoutée au bas de la catégorie choisie.
        """
        lignes = sec.get("lignes", [])
        if not (0 <= i < len(lignes)):
            return
        d = self.get_data()
        cibles = [(face, s) for face in ("recto", "verso")
                  for s in d.get(face, [])
                  if s is not sec and s.get("type") == "table"]
        if not cibles:
            if self.notifier:
                self.notifier("Aucune autre catégorie de tableau pour "
                              "recevoir cette ligne.", erreur=True)
            return
        if self.page is None:
            return
        ligne = lignes[i]
        terme = ligne[0] if isinstance(ligne, list) and ligne else ""

        def fabrique(cible):
            def choix(e):
                self.page.pop_dialog()
                self._deplacer_ligne(sec, i, cible)
            return choix

        tuiles = [
            ft.ListTile(
                leading=ft.Icon(ft.Icons.TABLE_CHART_OUTLINED),
                title=ft.Text(s.get("titre") or "(sans titre)", size=13),
                subtitle=ft.Text(
                    f"{face} · {len(s.get('lignes', []))} ligne(s)",
                    size=11, color=theme.MUTED),
                on_click=fabrique(s))
            for face, s in cibles]
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Déplacer « {terme or 'cette ligne'} » vers…"),
            content=ft.Column(tuiles, spacing=2, scroll=ft.ScrollMode.AUTO,
                              width=480, height=320),
            actions=[ft.TextButton(
                "Annuler", on_click=lambda e: self.page.pop_dialog())])
        self.page.show_dialog(dlg)

    def _deplacer_ligne(self, sec, i, cible):
        """Effectue le déplacement (ligne complète, complétée si le
        tableau de destination a plus de colonnes)."""
        lignes = sec.get("lignes", [])
        if not (0 <= i < len(lignes)):
            return
        ligne = list(lignes[i]) if isinstance(lignes[i], list) \
            else [lignes[i]]
        nb = len(cible.get("colonnes") or [])
        while nb and len(ligne) < nb:
            ligne.append("")
        cible.setdefault("lignes", []).append(ligne)
        del lignes[i]
        self._supprimer_si_vide(sec)
        self.on_structure()
        self.rebuild()
        if self.notifier:
            self.notifier(
                f"Ligne déplacée vers « {cible.get('titre') or '(sans titre)'} ».")

    def _encyclo_ligne(self, sec, i):
        """Remplit la définition depuis l'Encyclo si le terme y est connu."""
        from completion_wikipedia import definition_encyclo
        if i >= len(sec["lignes"]):
            return
        terme = sec["lignes"][i][0].strip()
        d = definition_encyclo(terme)
        if not d:
            if self.notifier:
                self.notifier(f"« {terme} » : pas de définition apprise "
                              "dans l'Encyclo.", erreur=True)
            return
        while len(sec["lignes"][i]) < 2:
            sec["lignes"][i].append("")
        sec["lignes"][i][1] = d
        self.on_structure()
        self.rebuild()
        if self.notifier:
            self.notifier(f"« {terme} » complété depuis l'Encyclo.")

    def _wiki_ligne(self, sec, i):
        """Propose l'alternative Wikipédia pour une ligne, même si une
        définition existe déjà.

        Si Wikipédia ne trouve pas d'article exact pour le terme, des
        articles les plus pertinents sont proposés au choix.
        """
        import threading
        from completion_wikipedia import _phrase
        import wikipedia_suggestions as ws
        if i >= len(sec["lignes"]):
            return
        terme = sec["lignes"][i][0].strip()
        if not terme:
            if self.notifier:
                self.notifier("Donne d'abord un terme sur cette ligne.",
                              erreur=True)
            return
        if self.notifier:
            self.notifier(f"Wikipédia : recherche de « {terme} »…")

        def travail():
            try:
                _t, extrait = ws.resume(terme)
                texte = _phrase(extrait)
                if not texte:
                    raise ValueError("résumé vide")
                self._montrer_alternative(sec, i, terme, texte)
            except Exception as exc:
                if ws.est_erreur_reseau(exc):
                    if self.notifier:
                        self.notifier(
                            "Wikipédia injoignable : vérifie ta connexion "
                            "Internet, puis réessaie.", erreur=True)
                    return
                # pas d'article exact : proposer les plus pertinents
                try:
                    suggestions = ws.rechercher_articles(terme)
                except Exception:
                    suggestions = []
                if suggestions and self.page is not None:
                    self._montrer_suggestions(sec, i, terme, suggestions)
                elif self.notifier:
                    self.notifier(f"Wikipédia : « {terme} » introuvable.",
                                  erreur=True)

        threading.Thread(target=travail, daemon=True).start()

    def _montrer_suggestions(self, sec, i, terme, suggestions):
        """Choix parmi les articles Wikipédia les plus pertinents, ou
        collage direct d'un lien Wikipédia."""
        if self.page is None:
            return
        import wikipedia_suggestions as ws

        def choisir(titre):
            def clic(e):
                self.page.pop_dialog()
                self._charger_alternative(sec, i, terme, titre)
            return clic

        def utiliser_lien():
            titre = ws.titre_depuis_lien(f_lien.value)
            if not titre:
                if self.notifier:
                    self.notifier("Colle un lien Wikipédia valide.",
                                  erreur=True)
                return
            self.page.pop_dialog()
            self._charger_alternative(sec, i, terme, titre)

        f_lien = ft.TextField(
            label="Lien Wikipédia (URL)",
            hint_text="https://fr.wikipedia.org/wiki/…",
            expand=True, on_submit=lambda e: utiliser_lien())
        tuiles = [
            ft.ListTile(
                leading=ft.Icon(ft.Icons.ARTICLE_OUTLINED),
                title=ft.Text(titre, size=13, weight=ft.FontWeight.BOLD),
                subtitle=ft.Text(
                    extrait[:160] + ("…" if len(extrait) > 160 else ""),
                    size=11, color=theme.MUTED),
                on_click=choisir(titre))
            for titre, extrait in suggestions]
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Pas d'article exact pour « {terme} »"),
            content=ft.Column([
                ft.Row([f_lien, ft.FilledTonalButton(
                    "Utiliser ce lien", icon=ft.Icons.LINK,
                    on_click=lambda e: utiliser_lien())], spacing=8),
                ft.Text("Ou choisis parmi les articles les plus pertinents :",
                        size=12, color=theme.MUTED),
                *tuiles,
            ], spacing=6, scroll=ft.ScrollMode.AUTO, width=560, height=360),
            actions=[ft.TextButton(
                "Annuler", on_click=lambda e: self.page.pop_dialog())])
        self.page.show_dialog(dlg)

    def _charger_alternative(self, sec, i, terme, titre):
        """Charge le résumé de l'article choisi dans les suggestions."""
        import threading
        from completion_wikipedia import _phrase
        import wikipedia_suggestions as ws
        if self.notifier:
            self.notifier(f"Wikipédia : lecture de « {titre} »…")

        def travail():
            try:
                _t, extrait = ws.resume(titre)
                texte = _phrase(extrait)
                if not texte:
                    raise ValueError("résumé vide")
                self._montrer_alternative(sec, i, terme, texte)
            except Exception as exc:
                if ws.est_erreur_reseau(exc):
                    if self.notifier:
                        self.notifier(
                            "Wikipédia injoignable : vérifie ta connexion "
                            "Internet, puis réessaie.", erreur=True)
                elif self.notifier:
                    self.notifier(f"Wikipédia : « {titre} » illisible.",
                                  erreur=True)

        threading.Thread(target=travail, daemon=True).start()

    def _montrer_alternative(self, sec, i, terme, texte):
        if self.page is None:
            return
        import re
        from wikipedia_suggestions import analyser_biographie

        # Biographie de personnalité : les années de naissance/mort vont
        # dans le titre de la ligne, et sont retirées du texte Wikipédia.
        suffixe, texte_net = analyser_biographie(texte)
        nouveau_terme = None
        if suffixe:
            texte = texte_net
            if not re.search(r"\(\s*\d{4}", terme):
                nouveau_terme = f"{terme} {suffixe}"

        def remplacer(e):
            self.page.pop_dialog()
            while len(sec["lignes"][i]) < 2:
                sec["lignes"][i].append("")
            if nouveau_terme:
                sec["lignes"][i][0] = nouveau_terme
            sec["lignes"][i][1] = texte
            self.on_structure()
            self.rebuild()
            if self.notifier:
                if nouveau_terme:
                    self.notifier(
                        f"« {terme} » : années {suffixe} ajoutées au titre, "
                        "dates retirées du texte.")
                else:
                    self.notifier(f"« {terme} » remplacé par la version "
                                  "Wikipédia.")

        note = (
            ft.Text(
                f"Années ajoutées au titre : {suffixe} — dates retirées du texte",
                size=11, italic=True, color=theme.MUTED)
            if nouveau_terme else ft.Container())
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Alternative Wikipédia — {terme}"),
            content=ft.Container(
                content=ft.Column([ft.Text(texte, size=13, selectable=True),
                                   note], spacing=8,
                                  scroll=ft.ScrollMode.AUTO),
                width=540, height=320),
            actions=[ft.TextButton(
                "Annuler", on_click=lambda e: self.page.pop_dialog()),
                ft.FilledButton("Remplacer la définition",
                                on_click=remplacer)])
        self.page.show_dialog(dlg)

    def _sur_expansion(self, sec, e):
        """Mémorise l'état déplié/plié d'une catégorie pour que les
        reconstructions (ajout/suppression/déplacement de ligne, couleur…)
        ne referment pas la catégorie en cours d'édition."""
        try:
            ouvert = bool(e.control.expanded)
        except Exception:
            ouvert = id(sec) not in self.ouverts
        if ouvert:
            self.ouverts.add(id(sec))
        else:
            self.ouverts.discard(id(sec))

    def _champ(self, sec, cle, callback):
        def handler(e):
            sec[cle] = e.control.value
            callback()
        return handler

    def _changer_couleur(self, sec, hexval):
        """Couleur du bandeau de la catégorie (None = auto par n°)."""
        if hexval:
            sec["couleur"] = hexval.lstrip("#").upper()
        else:
            sec.pop("couleur", None)
        self.on_structure()
        self.rebuild()

    def _champ_hex(self, sec):
        """Saisie libre du code couleur (6 chiffres hexadécimaux)."""
        import re

        def handler(e):
            v = (e.control.value or "").strip().lstrip("#")
            if not re.fullmatch(r"[0-9A-Fa-f]{6}", v):
                return          # frappe en cours : on n'applique pas
            sec["couleur"] = v.upper()
            self.on_contenu()   # l'aperçu (et le .docx) suit
        return handler

    def _editeur_contenu(self, sec: dict) -> ft.Control:
        from completion_wikipedia import case_a_completer, definition_encyclo
        t = sec.get("type", "texte")

        def maj_cle(cle, convertisseur):
            def handler(e):
                sec[cle] = convertisseur(e.control.value)
                self.on_contenu()
            return handler

        def zone_suggestion(cibles, appliquer):
            """Suggestion Encyclo en direct : pour la première case vide
            dont le terme est connu, proposer sa définition apprise."""
            zone = ft.Column(spacing=4)

            def maj():
                zone.controls = []
                try:
                    import memoire
                    g = memoire.charger().get("glossaire", {})
                except Exception:
                    g = {}
                for cle, terme, detail in cibles():
                    if detail and not case_a_completer(detail):
                        continue
                    d = definition_encyclo(terme, g)
                    if not d:
                        continue
                    zone.controls.append(ft.Container(
                        content=ft.Column([
                            ft.Text(f"« {terme} » est dans ton Encyclo :",
                                    size=11, color=theme.MUTED),
                            ft.Text(d[:110] + ("…" if len(d) > 110 else ""),
                                    size=11, italic=True),
                            ft.TextButton(
                                "Utiliser cette définition",
                                on_click=lambda e, c=cle, d=d:
                                appliquer(c, d)),
                        ], spacing=2),
                        bgcolor="#FF173A38", border_radius=8, padding=8))
                    break
            return zone, maj

        if t == "liste":
            zone, maj_zone = zone_suggestion(
                lambda: [(i, it.get("terme", ""), it.get("detail", ""))
                         for i, it in enumerate(sec.get("items", []))
                         if isinstance(it, dict)],
                lambda i, d: appliquer(i, d))

            def maj_liste(e=None):
                sec["items"] = texte_vers_items(f.value)
                self.on_contenu()
                maj_zone()

            def appliquer(i, d):
                sec["items"][i]["detail"] = d
                f.value = items_vers_texte(sec["items"])
                self.on_contenu()
                maj_zone()

            f = ft.TextField(
                value=items_vers_texte(sec.get("items")), multiline=True,
                min_lines=3, max_lines=8, expand=True,
                hint_text="Une ligne par point : Terme : détail",
                on_change=maj_liste)
            maj_zone()
            return ft.Column([f, zone], spacing=6)
        if t == "table":
            return self._editeur_table(sec)
        if t == "attention":
            return ft.TextField(
                value=sec.get("texte", ""), multiline=True, min_lines=2,
                label="Texte d'attention",
                on_change=maj_cle("texte", str))
        return ft.TextField(
            value=paragraphes_vers_texte(sec.get("paragraphes")),
            multiline=True, min_lines=3, max_lines=10,
            label="Paragraphes (séparés par une ligne vide)",
            on_change=maj_cle("paragraphes", texte_vers_paragraphes))

    # ------------------------------------------------------- opérations
    def _changer_type(self, sec, nouveau):
        sec["type"] = nouveau
        sec.pop("items", None)
        sec.pop("colonnes", None)
        sec.pop("lignes", None)
        sec.pop("paragraphes", None)
        sec.pop("texte", None)
        self.on_structure()
        self.rebuild()

    def _changer_face(self, sec, face):
        ancienne = sec.get("face", "recto")
        d = self.get_data()
        if ancienne in d and sec in d[ancienne]:
            d[ancienne].remove(sec)
        d.setdefault(face, []).append(sec)
        sec["face"] = face
        # renumérotation des deux faces
        for f in ("recto", "verso"):
            for i, s in enumerate(d.get(f, []), 1):
                s["numero"] = i
        self.on_structure()
        self.rebuild()

    def _changer_numero(self, sec, valeur):
        try:
            sec["numero"] = int(valeur)
        except (TypeError, ValueError):
            sec["numero"] = None
        self.on_contenu()

    def _deplacer(self, sec, sens):
        d = self.get_data()
        face = sec.get("face", "recto")
        secs = d.get(face, [])
        if sec not in secs:
            return
        i = secs.index(sec)
        j = i + sens
        if not (0 <= j < len(secs)):
            return
        secs[i], secs[j] = secs[j], secs[i]
        for k, s in enumerate(secs, 1):
            s["numero"] = k
        self.on_structure()
        self.rebuild()

    def _supprimer(self, sec):
        d = self.get_data()
        face = sec.get("face", "recto")
        if sec in d.get(face, []):
            d[face].remove(sec)
        for f in ("recto", "verso"):
            for i, s in enumerate(d.get(f, []), 1):
                s["numero"] = i
        self.on_structure()
        self.rebuild()

    def ajouter(self, face: str):
        d = self.get_data()
        secs = d.setdefault(face, [])
        secs.append({
            "type": "liste", "titre": "Nouvelle section", "face": face,
            "numero": len(secs) + 1, "items": [],
        })
        self.on_structure()
        self.rebuild()
