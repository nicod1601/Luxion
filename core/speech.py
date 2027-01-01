"""Nettoie une phrase dictée pour qu'elle devienne un ordre."""
import re

UNITS = ("zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize "
         "quatorze quinze seize").split()
NUMBERS = {w: i for i, w in enumerate(UNITS)}
NUMBERS.update({"une": 1, "dix sept": 17, "dix huit": 18, "dix neuf": 19})
for tens, value in (("vingt", 20), ("trente", 30), ("quarante", 40), ("cinquante", 50)):
    NUMBERS[tens] = value
    NUMBERS[f"{tens} et un"] = value + 1
    for unit in range(2, 10):
        NUMBERS[f"{tens} {UNITS[unit]}"] = value + unit
NUMBERS["soixante"] = 60

# Le petit modèle ne connaît pas forcément « Luxion » : on accepte des sons proches
WAKE = r"^(?:luxion|lux ion|luxe ion|luxe|lucien|lucion)\b\s*"


def normalize(text: str) -> str:
    text = text.lower().replace("-", " ").strip()

    def number(match):
        return f"dans {NUMBERS[match.group(1)]} min"

    words = "|".join(sorted(NUMBERS, key=len, reverse=True))
    text = re.sub(rf"\bdans ({words}) minutes?\b", number, text)
    text = text.replace("rappelle moi", "rappelle-moi").replace("p c", "pc")
    return re.sub(r"^ouvr(?:es|ir)\b", "ouvre", text)


def after_wake_word(text: str, name: str):
    """Renvoie l'ordre si la phrase commence par le nom, sinon None."""
    match = re.match(rf"{WAKE}|^{re.escape(name.lower())}\b\s*", text.lower())
    return text[match.end():] if match else None
