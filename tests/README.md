# Tests headless de Fiches-Révision

Les tests construisent l'interface Flet avec une page factice et utilisent
uniquement des dossiers temporaires (`LOCALAPPDATA` isolé) : aucune donnée
utilisateur n'est touchée et aucun réseau n'est nécessaire.

Lancer toute la suite :

```bash
python tests/run_tests.py
```

Ou un test seul :

```bash
python tests/test_ui.py
```
