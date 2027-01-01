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
    (r"^(?:ferme[- ]toi|éteins[- ]toi|dors)$", "dormir"),
    (r"^(?:allume|réveille)[- ]toi$", "reveiller"),
    (r"^(?:balade|promène[- ]toi)$", "balade"),
    (r"^cherche (.+)$", "chercher"),
    (r"^note (.+)$", "noter"),
    (r"^(?:mes )?notes$", "notes"),
    (r"^rappelle[- ]moi dans (\d+) ?min(?:utes?)? (.+)$", "rappel"),
    (r"^(?:résumé|bilan|qu'est[- ]ce que j'ai fait)\s*\??$", "bilan"),
    (r"^(?:état|etat) (?:du )?pc$", "etat"),
    (r"^(?:quitte|au revoir)$", "quitter"),
    (r"^v[ée]rifie[rz]? .*mises? [àa] jour.*$", "maj"),
    (r"^(?:mets?|mettre|mais) (?:[àa] jour)(?: .*)?$", "installer"),
    (r"^(?:(?:fais|lance|installe) )?(?:(?:les|mes) )?mises? [àa] jour(?: .*)?$", "installer"),
    (r"^apprends? (?:mon appel|ma voix)$", "apprendre"),
    (r"^(?:ouvre (?:le )?)?(?:panneau|menu)$", "panneau"),
    (r"^(?:tais[- ]toi|silence)$", "silence"),
    (r"^parle$", "parler"),
    (r"^(?:ouvr(?:e|es|ir)|lance[sr]?|démarre[sr]?)(?:[- ]moi)? (.+)$", "ouvrir"),
]


def parse(text: str) -> Command:
    text = text.strip()
    text = re.sub(r"^(?:(?:est[- ]ce que )?(?:tu )?peux(?:[- ]tu)?|je veux que tu) ", "", text, flags=re.I)
    text = re.sub(r" (?:s'il te pla[iî]t|stp)$", "", text, flags=re.I)
    for pattern, action in PATTERNS:
        match = re.match(pattern, text, re.IGNORECASE)
        if match:
            return Command(action, "|".join(match.groups()) if match.groups() else "")
    return Command("inconnu", text)
