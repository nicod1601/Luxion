"""Nettoie une phrase dictée pour qu'elle devienne un ordre."""
import re
from difflib import SequenceMatcher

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
NAME = r"(?:luxion|lux ion|luxe ion|luc sion|lucien|lucion|luxe)"
OK = r"(?:ok|okay|oké|okey|hockey|hoquet|au quai)"
WAKE = re.compile(rf"\b(?:{OK} {NAME}|(?:allume|réveille) toi {NAME})\b")
STOP = re.compile(rf"\b(?:stop(?:pe)? {NAME}|{NAME} stop)\b")
SLEEP = re.compile(rf"\b(?:{NAME} ferme toi|ferme toi {NAME})\b")


def clean(text: str) -> str:
    return " ".join(text.lower().replace("-", " ").split())


def words_to_digits(text: str) -> str:
    """« douze fois sept » -> « 12 fois 7 »."""
    words = "|".join(sorted((w for w in NUMBERS if w not in ("un", "une")), key=len, reverse=True))
    text = re.sub(rf"(?<![\w-])({words})(?![\w-])", lambda m: str(NUMBERS[m[1]]), text)
    return re.sub(r"(?<![\w-])une?(?= (?:plus|moins|fois)\b)|(?<=plus )une?\b|(?<=moins )une?\b|(?<=fois )une?\b",
                  "1", text)


def strip_punctuation(text: str) -> str:
    """Retire la ponctuation de Whisper, sans toucher aux nombres (2,5 ou 18:30)."""
    text = re.sub(r"(?<!\d)[.,:]|[.,:](?!\d)|[!?;«»\"…]", " ", text)
    return " ".join(text.split())


def speakable(text: str, limit: int = 300) -> str:
    """Texte agréable à entendre : ni liens ni symboles, et pas trop long."""
    text = re.sub(r"https?://\S+", "un lien", text)
    text = re.sub(r"[●«»…*_#|]|[\U0001F000-\U0001FAFF]", " ", text).replace("\n", ". ")
    text = " ".join(text.replace(":.", ":").split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return (cut[:end + 1] if end > 60 else cut.rsplit(" ", 1)[0]) + " La suite est à l'écran."


def normalize(text: str) -> str:
    text = text.lower().replace("-", " ").strip()

    def number(match):
        return f"dans {NUMBERS[match.group(1)]} min"

    words = "|".join(sorted(NUMBERS, key=len, reverse=True))
    text = re.sub(rf"\bdans ({words}) minutes?\b", number, text)
    text = text.replace("rappelle moi", "rappelle-moi").replace("p c", "pc")
    return re.sub(r"^ouvr(?:es|ir)\b", "ouvre", text)


OK_WORDS = {"ok", "okay", "oké", "okey", "hockey", "hoquet", "quai", "oh", "au", "eau"}


def find_wake(said: str, learned=()):
    """Renvoie ce qui suit « OK Luxion » (même mal transcrit), sinon None."""
    match = WAKE.search(said)
    if match:
        return said[match.end():].strip()
    words = said.split()
    for phrase in learned:  # ta façon de le dire, apprise avec « apprends mon appel »
        n = len(phrase.split())
        if SequenceMatcher(None, " ".join(words[:n]), phrase).ratio() >= 0.85:
            return " ".join(words[n:])
    for i in range(len(words)):
        # après « ok » on est tolérant ; sans « ok », il faut un nom très proche en début de phrase
        if words[i] in OK_WORDS:
            start, minimum = i + 1, 0.6
        elif i == 0:
            start, minimum = 0, 0.8
        else:
            continue
        score, end = 0.0, start
        for n in (1, 2, 3):
            heard = "".join(words[start:start + n]).replace("'", "")
            for name in ("luxion", "lucien"):
                ratio = SequenceMatcher(None, heard, name).ratio()
                if ratio > score:
                    score, end = ratio, start + n
        if score >= minimum:
            return " ".join(words[end:])
    return None
