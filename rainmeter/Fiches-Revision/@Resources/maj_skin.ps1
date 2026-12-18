# Met a jour les stats du skin Fiches-Revision depuis la memoire, puis rafraichit.
import os
import sys

# chemin de l'application : ecrit par l'installeur et l'appli
# (%LOCALAPPDATA%\Fiches-Revision\chemin_app.txt), repli : dossier courant
candidats = [
    os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                 "Fiches-Revision", "chemin_app.txt"),
    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                 "chemin_app.txt"),
]
app = None
for c in candidats:
    try:
        with open(c, encoding="utf-8-sig") as f:
            chemin = f.read().strip()
        if chemin and os.path.isdir(chemin):
            app = chemin
            break
    except OSError:
        continue
if not app:
    app = os.path.expanduser(r"~\fiches-revision")   # ancien install
sys.path.insert(0, app)
import memoire

memoire.exporter_rainmeter()
memoire.rafraichir_rainmeter()
