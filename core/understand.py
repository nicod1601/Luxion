"""Rend la compréhension plus souple : hésitations, à-peu-près et ordres enchaînés."""
import re
from difflib import SequenceMatcher

from core.commands import parse

FILLERS = re.compile(r"^(?:(?:euh|heu|hum|alors|bon|dis(?:[- ]moi)?|hey|hé|maintenant)\b[ ,]*)+"
                     r"|[ ,]+(?:s'il te pla[iî]t|stp|merci|euh)$|\b(?:euh|heu|hum)\b ?", re.I)
CHAIN = re.compile(r"[ ,]+(?:et puis|et ensuite|puis|ensuite|et)\s+", re.I)

# Rien ici ne supprime, n'installe, n'envoie ni ne ferme
SAFE = {"ouvrir", "chercher", "aller", "balade", "rester", "venir", "concentration", "meteo",
        "heure", "date", "plus_fort", "moins_fort", "muet", "lecture", "suivant", "precedent",
        "capture", "tableau", "bilan", "etat", "afficher", "bureau", "discord_aller",
        "discord_micro", "discord_casque", "placer", "agrandir", "reduire", "contacts", "serveurs", "amis", "salons"}

# Phrases de référence pour rattraper un mot mal entendu
KNOWN = ("quelle heure est-il", "monte le son", "baisse le son", "coupe le son",
         "mets en pause", "musique suivante", "musique précédente", "capture d'écran",
         "tableau de bord", "état pc", "coupe mon micro", "coupe le casque",
         "réduis tout", "va à gauche", "va à droite", "va au centre", "balade")


def polish(text: str) -> str:
    """Enlève les hésitations, puis rapproche d'un ordre connu si la phrase en est très proche."""
    text = " ".join(FILLERS.sub("", text.strip()).split()) or text.strip()
    if parse(text).action != "inconnu":
        return text
    score, best = max((SequenceMatcher(None, text.lower(), k).ratio(), k) for k in KNOWN)
    return best if score >= 0.85 else text


def split(text: str) -> list:
    """« ouvre discord et monte le son » -> deux ordres, seulement s'ils sont tous sans risque."""
    parts = [p for p in CHAIN.split(text) if p.strip()]
    if len(parts) > 1 and all(parse(p).action in SAFE for p in parts):
        return parts
    return [text]
