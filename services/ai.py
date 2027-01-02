"""IA locale facultative (Ollama) : traduit une phrase libre en ordre Luxion.

Tout reste sur le PC. L'IA ne fait que proposer un texte ; Luxion le vérifie
comme si tu l'avais écrit.
"""
import json
import threading
import urllib.request

from PySide6.QtCore import QObject, Signal

from core.aide import ENTRIES

SERVER = "http://127.0.0.1:11434"


def prompt() -> str:
    orders = "\n".join(f"- {e.usage} : {e.description}" for e in ENTRIES)
    return ("Tu traduis une phrase en français en UN ordre de la liste, en remplaçant les <...>.\n"
            "Réponds en JSON : {\"ordre\": \"...\"}. Si aucun ordre ne correspond vraiment, "
            "ou si la phrase dit de ne pas faire quelque chose, réponds {\"ordre\": \"\"}.\n"
            "N'invente ni nom ni message.\nOrdres :\n" + orders)


def _call(path: str, payload=None, timeout: float = 40) -> dict:
    data = json.dumps(payload).encode() if payload else None
    request = urllib.request.Request(SERVER + path, data, {"Content-Type": "application/json"})
    # sans proxy : la demande ne doit pas quitter le PC
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=timeout) as answer:
        return json.load(answer)


def translate(text: str, model: str = "", call=_call) -> str:
    """« » si l'IA est absente ou n'a pas trouvé."""
    try:
        model = model or call("/api/tags", timeout=2)["models"][0]["name"]
        answer = call("/api/chat", {
            "model": model, "stream": False, "format": "json", "options": {"temperature": 0},
            "messages": [{"role": "system", "content": prompt()},
                         {"role": "user", "content": text}]})
        order = json.loads(answer["message"]["content"]).get("ordre", "")
        return order.strip() if isinstance(order, str) and len(order) < 300 else ""
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return ""


class Assistant(QObject):
    done = Signal(int, str, str)  # numéro, ta phrase, ordre proposé

    def __init__(self, model: str = ""):
        super().__init__()
        self.model = model

    def ask(self, number: int, text: str):
        threading.Thread(target=lambda: self.done.emit(number, text, translate(text, self.model)),
                         daemon=True).start()
