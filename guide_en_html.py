# -*- coding: utf-8 -*-
"""
Convertit GUIDE.md en page HTML stylée (palette du panneau) et l'installe
dans le skin Rainmeter, où le bouton « Guide » l'ouvre dans le navigateur.

Usage :
    python guide_en_html.py
"""
import os

import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
GUIDE_MD = os.path.join(HERE, "GUIDE.md")

# Skins cibles : copie du dépôt + skin installé
CIBLES = [
    os.path.join(HERE, "rainmeter", "Fiches-Revision", "@Resources"),
    os.path.expanduser("~") + "/Documents/Rainmeter/Skins/Fiches-Revision/@Resources",
]

CSS = """
:root {
  --paper: #f8faff; --card: #ffffff; --ink: #182742; --muted: #69778f;
  --blue: #4960ee; --teal: #219991; --line: #dde4f0;
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--paper); color: var(--ink);
  font-family: "Segoe UI", sans-serif; font-size: 15px; line-height: 1.55;
}
.page { max-width: 860px; margin: 24px auto 60px; padding: 0 20px; }
h1 {
  font-size: 30px; color: var(--ink); border-bottom: 3px solid var(--blue);
  padding-bottom: 10px;
}
h2 {
  font-size: 21px; color: var(--blue); margin-top: 38px;
  border-bottom: 1px solid var(--line); padding-bottom: 6px;
}
h3 { font-size: 17px; color: var(--teal); margin-top: 26px; }
blockquote {
  margin: 16px 0; padding: 12px 18px; background: var(--card);
  border-left: 4px solid var(--teal); border-radius: 8px; color: var(--muted);
}
table {
  border-collapse: collapse; width: 100%; margin: 14px 0;
  background: var(--card); border-radius: 10px; overflow: hidden;
  box-shadow: 0 1px 3px rgba(24,39,66,.08);
}
th { background: var(--blue); color: #fff; text-align: left; }
th, td { padding: 8px 12px; border: 1px solid var(--line); font-size: 14px; }
tr:nth-child(even) td { background: #f4f6fd; }
code {
  background: #eef1fb; color: #3a3fd4; border-radius: 5px;
  padding: 1px 6px; font-family: Consolas, monospace; font-size: 13px;
}
pre {
  background: #182742; color: #dfe6ff; border-radius: 12px;
  padding: 14px 18px; overflow-x: auto;
}
pre code { background: none; color: inherit; padding: 0; }
a { color: var(--blue); text-decoration: none; }
a:hover { text-decoration: underline; }
li { margin: 3px 0; }
.entete {
  background: var(--card); border-radius: 14px; padding: 14px 22px;
  box-shadow: 0 2px 6px rgba(24,39,66,.10); margin-bottom: 22px;
  display: flex; align-items: center; gap: 14px;
}
.pastille {
  width: 44px; height: 44px; border-radius: 10px; background: #ebee ff;
  background: #ebeeff; color: var(--blue); font-weight: 600; font-size: 20px;
  display: flex; align-items: center; justify-content: center;
}
.entete .t { font-weight: 600; font-size: 17px; }
.entete .s { color: var(--muted); font-size: 12px; }
"""


def main():
    with open(GUIDE_MD, encoding="utf-8") as f:
        md = f.read()
    corps = markdown.markdown(md, extensions=["tables", "fenced_code"])
    html = f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<title>Fiches-Revision — Guide</title><style>{CSS}</style></head>
<body><div class="page">
<div class="entete"><div class="pastille">F</div>
<div><div class="t">Fiches-Revision — Guide de l'application</div>
<div class="s">fiches de révision A4 paysage · mémoire d'apprentissage · sources ouvertes</div>
</div></div>
{corps}
</div></body></html>"""
    for dossier in CIBLES:
        try:
            os.makedirs(dossier, exist_ok=True)
            cible = os.path.join(dossier, "guide.html")
            with open(cible, "w", encoding="utf-8") as f:
                f.write(html)
            print("écrit :", cible)
        except OSError as e:
            print("ignoré :", dossier, e)


if __name__ == "__main__":
    main()
