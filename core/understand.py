"""Rend la compréhension plus souple : hésitations, à-peu-près et ordres enchaînés."""
import re
from difflib import SequenceMatcher

from core.commands import parse
from core.intent import interpret, trim

FILLERS = re.compile(r"^(?:(?:euh|heu|hum|alors|bon|dis(?=[ ,]+(?:tu|est|peux|luxion)\b)|hey|hé|maintenant)\b[ ,]*)+"
                     r"|[ ,]+(?:s'il te pla[iî]t|stp|merci|euh)$|\b(?:euh|heu|hum)\b ?", re.I)
CHAIN = re.compile(r"[ ,]+(?:et puis|et ensuite|puis|ensuite|et)\s+", re.I)

# Rien ici ne supprime, n'installe, n'envoie ni ne ferme
SAFE = {"ouvrir", "chercher", "aller", "balade", "rester", "venir", "concentration", "meteo",
        "heure", "date", "plus_fort", "moins_fort", "muet", "lecture", "suivant", "precedent",
        "capture", "tableau", "bilan", "etat", "afficher", "bureau", "discord_aller",
        "discord_micro", "discord_casque", "placer", "agrandir", "reduire", "contacts", "serveurs", "amis", "salons",
        "vs_projets", "vs_ouvrir", "vs_git", "vs_terminal", "quelle_voix"}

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


# Ordres sans risque ou qui demandent déjà leur propre accord
ASK_FIRST = {"installer", "maj_luxion", "quitter", "sans_rappel", "taper"}


def resolve(text: str, memory=None) -> str:
    """Ta phrase -> l'ordre à exécuter (inchangée si rien n'est trouvé)."""
    learned = memory.recall(text) if memory else None
    if learned:
        return learned
    action = parse(text).action
    # ces ordres très larges peuvent attraper une tournure qui veut dire autre chose :
    # « écris dans mes notes… », « trouve … sur internet », « lance la musique »
    wider = {"ouvrir": None, "taper": {"noter"}, "trouver": {"chercher"}}
    if action == "inconnu" or action in wider:
        guess = interpret(text)
        if guess:
            meant = parse(guess).action
            allowed = wider.get(action)
            if meant not in ("inconnu", action) and (allowed is None or meant in allowed):
                return guess
    if action == "inconnu":  # « tu peux formater le code » -> « formate le code »
        plain = trim(text)
        if plain != text and parse(plain).action not in ("inconnu", "ouvrir", "fermer", "taper"):
            return plain
    return text


def split(text: str, memory=None) -> list:
    """« ouvre discord et monte le son » -> deux ordres, seulement s'ils sont tous sans risque."""
    parts = [p for p in CHAIN.split(text) if p.strip()]
    if len(parts) > 1:
        orders = [resolve(p, memory) for p in parts]
        if all(parse(o).action in SAFE for o in orders):
            return orders
    return [resolve(text, memory)]
