"""Interprète les ordres tapés. Ne dépend pas de l'interface."""
import re
from dataclasses import dataclass


@dataclass
class Command:
    action: str
    arg: str = ""


PATTERNS = [
    (r"^(aide|help)$", "aide"),
    (r"^viens(?: ici)?$", "venir"),
    (r"^va (?:en |au |à )?(haut|bas|gauche|droite|centre)$", "aller"),
    (r"^(?:reste|stop|pause)$", "rester"),
    (r"^(?:balade|promène[- ]toi)$", "balade"),
    (r"^cherche (.+)$", "chercher"),
    (r"^note (.+)$", "noter"),
    (r"^(?:mes )?notes$", "notes"),
    (r"^rappelle[- ]moi dans (\d+) ?min(?:utes?)? (.+)$", "rappel"),
    (r"^(?:résumé|bilan|qu'est[- ]ce que j'ai fait)\s*\??$", "bilan"),
    (r"^(?:état|etat) (?:du )?pc$", "etat"),
    (r"^(?:quitte|au revoir)$", "quitter"),
    (r"^(?:vérifie(?:r)? )?(?:les )?mises? à jour$", "maj"),
    (r"^(?:ouvre (?:le )?)?(?:panneau|menu)$", "panneau"),
    (r"^(?:tais[- ]toi|silence)$", "silence"),
    (r"^parle$", "parler"),
    (r"^(?:ouvre|lance) (.+)$", "ouvrir"),
]


def parse(text: str) -> Command:
    text = text.strip()
    for pattern, action in PATTERNS:
        match = re.match(pattern, text, re.IGNORECASE)
        if match:
            return Command(action, "|".join(match.groups()) if match.groups() else "")
    return Command("inconnu", text)
