# -*- coding: utf-8 -*-
"""Génère les icônes de personnalisation dans icones/*.png (une fois)."""
import os

from PIL import Image, ImageDraw, ImageFont

CHOIX = {
    "psi":     ("Ψ", "#5b4b8a", "C:/Windows/Fonts/seguisym.ttf"),
    "etoile":  ("★", "#c98a00", "C:/Windows/Fonts/seguisym.ttf"),
    "cerveau": ("◉", "#2a7a9d", "C:/Windows/Fonts/seguisym.ttf"),
    "livre":   ("▤", "#2a7a3b", "C:/Windows/Fonts/seguisym.ttf"),
    "idee":    ("✦", "#b34700", "C:/Windows/Fonts/seguisym.ttf"),
    "reseau":  ("⌘", "#8a2a5b", "C:/Windows/Fonts/seguisym.ttf"),
}

os.makedirs("icones", exist_ok=True)
TAILLE = 64
bande = Image.new("RGB", (TAILLE * len(CHOIX), TAILLE), "white")
for i, (cle, (glyphe, couleur, police)) in enumerate(CHOIX.items()):
    img = Image.new("RGBA", (TAILLE, TAILLE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 2, TAILLE - 3, TAILLE - 3], radius=12,
                        fill=couleur)
    try:
        f = ImageFont.truetype(police, 38)
    except OSError:
        f = ImageFont.load_default()
    bbox = d.textbbox((0, 0), glyphe, font=f)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((TAILLE - w) / 2 - bbox[0], (TAILLE - h) / 2 - bbox[1]),
           glyphe, font=f, fill="white")
    img.save(f"icones/{cle}.png")
    bande.paste(img, (i * TAILLE, 0))
bande.save(r"C:/Users/Hichem/.vibe/scratch/icones_apercu.png")
print("OK :", ", ".join(CHOIX))
