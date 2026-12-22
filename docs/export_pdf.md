# Export PDF des fiches

## Utilisation

Dans la vue **Fiche**, clique sur **Exporter en PDF**. L'application :

1. enregistre la fiche JSON et régénère le `.docx` à jour ;
2. convertit le fichier DOCX effectivement produit en PDF ;
3. affiche le nom du PDF dans le message de confirmation.

Le bouton **Générer le .docx** conserve son comportement initial et ne fait
aucune conversion.

## Convertisseurs

- **Microsoft Word via COM** est utilisé en priorité. Une instance privée et
  invisible est ouverte, puis le document et Word sont fermés, y compris en
  cas d'erreur.
- **LibreOffice/soffice** est utilisé en repli avec `--headless` si Word ou
  `pywin32` est indisponible.
- Si les deux sont indisponibles, l'erreur indique clairement les deux
  causes et invite à installer Word ou LibreOffice.

La conversion réelle nécessite donc Word ou LibreOffice sur le poste. Les
tests headless simulent les convertisseurs et ne lancent aucun logiciel de
bureau.

## Fichiers et sécurité

Sans destination explicite, les exports sont nommés `fiche.pdf`,
`fiche (2).pdf`, etc. Un PDF existant n'est jamais écrasé. Si un convertisseur
laisse un fichier partiel après un échec, ce fichier est supprimé avant le
repli ou l'affichage de l'erreur.

Le module est `export_pdf.py`. Son API principale est :

```python
from export_pdf import exporter_pdf
chemin_pdf = exporter_pdf("ma_fiche.docx")
```

## Vérification

```bash
python tests/test_export_pdf.py
python tests/run_tests.py
```

Les tests couvrent les noms uniques, la protection des fichiers existants,
le chemin Word COM simulé, le repli LibreOffice, les erreurs et l'absence de
DOCX source.
