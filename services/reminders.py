"""Rappels : compréhension de l'heure et sauvegarde sur disque."""
import json
import re
from datetime import datetime, timedelta

from core.config import DATA_DIR
from core.speech import NUMBERS

N = r"(?:\d+|" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r")"
UNIT = r"(?:secondes?|sec|minutes?|mins?|mn|heures?|h)(?![a-zé])"
START = re.compile(r"^(?:rappelle[- ]moi|me rappeler|(?:(?:mets|crée|ajoute)[- ](?:moi )?)?(?:un )?rappel)\b", re.I)
IN = re.compile(rf"\bdans ({N}) ?({UNIT})(?: ?(et demie?|{N}(?: ?(?:min(?:utes?)?))?(?![\w'])))?", re.I)
AT = re.compile(r"\b(demain )?[àa] (\d{1,2}) ?(?:h|:|heures?) ?(\d{2})?(?![\w])", re.I)


def _int(word):
    return int(word) if word.isdigit() else NUMBERS[word.lower()]


def parse(text, now=None):
    """Renvoie (échéance ou None, message), ou None si ce n'est pas un rappel."""
    start = START.match(text.strip())
    if not start:
        return None
    rest, now, due = text.strip()[start.end():], now or datetime.now(), None
    if m := IN.search(rest):
        unit = m[2][0].lower()
        size = {"s": 1, "m": 60, "h": 3600}[unit]
        seconds = _int(m[1]) * size
        if extra := m[3]:
            if extra.startswith("et"):
                seconds += size // 2
            elif unit == "h":  # « 1h30 »
                seconds += _int(extra.split("min")[0].strip()) * 60
            else:  # le nombre fait partie du message
                rest = rest[:m.end()] + " " + extra + rest[m.end():]
        if 0 < seconds <= 7 * 86400:
            due = now + timedelta(seconds=seconds)
    elif m := AT.search(rest):
        hour, minute = int(m[2]), int(m[3] or 0)
        if hour < 24 and minute < 60:
            due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if m[1] or due <= now:
                due += timedelta(days=1)
    if m:
        rest = rest[:m.start()] + " " + rest[m.end():]
    message = re.sub(r"^(?:de |d'|que |pour )", "", " ".join(rest.split()), flags=re.I)
    return due, message or "c'est l'heure !"


class Reminders:
    def __init__(self):
        self.path = DATA_DIR / "rappels.json"
        try:
            self.items = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.items = []

    def _save(self):
        self.path.write_text(json.dumps(self.items, ensure_ascii=False), encoding="utf-8")

    def add(self, due, message):
        self.items.append([due.timestamp(), message])
        self._save()

    def pop_due(self):
        now = datetime.now().timestamp()
        due = [m for t, m in self.items if t <= now]
        if due:
            self.items = [i for i in self.items if i[0] > now]
            self._save()
        return due

    def clear(self):
        self.items = []
        self._save()

    def summary(self):
        return "\n".join(f"{datetime.fromtimestamp(t):%d/%m %H:%M} - {m}"
                         for t, m in sorted(self.items)) or "Aucun rappel."
