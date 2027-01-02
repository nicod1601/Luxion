"""Vraies voix : un enregistrement remplace la voix de synthèse pour une phrase.

Les fichiers sont dans voix_perso/, nommés d'après la phrase (« je-t-ecoute.wav »).
Plusieurs prises possibles : « je-t-ecoute-2.wav », Luxion en choisit une au hasard.
"""
import random
import re
import unicodedata
from pathlib import Path

from core.config import ROOT

FOLDER = ROOT / "voix_perso"
EXTENSIONS = (".wav", ".mp3", ".ogg", ".m4a")

# les phrases qu'il redit souvent : enregistrer_voix.py les propose une par une
PHRASES = (
    "Oui ?", "Je t'écoute.", "Dis-moi.", "D'accord.", "Ça marche.", "OK.",
    "C'est noté.", "Je garde ça.", "C'est fait.", "C'est écrit.", "C'est parti.",
    "Me revoilà.", "Je m'éteins. À plus tard.", "Bonjour ! Je suis Luxion.",
    "Avec plaisir.", "Quand tu veux.", "Coucou ! Je suis là.", "Je ne bouge plus.",
    "Comme ça ?", "Que dois-je chercher ?", "Ça fait un moment. Petite pause ?",
)


def slug(text: str) -> str:
    plain = unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:80]


def find(text: str, folder: Path = FOLDER):
    """Un enregistrement de cette phrase, sinon None."""
    name = slug(text)
    if not name or not folder.is_dir():
        return None
    takes = re.compile(rf"{re.escape(name)}(?:-\d)?$")
    found = [p for p in folder.iterdir()
             if p.suffix.lower() in EXTENSIONS and takes.match(p.stem.lower())]
    return random.choice(found) if found else None
