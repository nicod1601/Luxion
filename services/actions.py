"""Actions sur le PC. Liste fermée : aucune commande système libre."""
import os
import webbrowser
from urllib.parse import quote_plus

APPS = {"explorateur": "explorer", "bloc-notes": "notepad", "calculatrice": "calc",
        "chrome": "chrome", "edge": "msedge", "vscode": "code",
        "terminal": "cmd", "discord": "discord:"}


def open_target(name: str) -> str:
    key = name.lower().strip()
    if key in APPS:
        try:
            os.startfile(APPS[key])
        except (OSError, AttributeError):
            return f"Impossible d'ouvrir {key}."
        return f"J'ouvre {key}."
    if "." in key and " " not in key and "\\" not in key and "/" not in key \
            and ":" not in key:
        webbrowser.open("https://" + key)
        return f"J'ouvre {key}."
    return (f"Je ne trouve pas « {key} ». Dis « actualise mes applications », "
            "ou ajoute-la depuis l'icône près de l'horloge.")


def search(text: str) -> str:
    webbrowser.open("https://www.google.com/search?q=" + quote_plus(text))
    return "Je lance la recherche sur Google."


def system_status() -> str:
    try:
        import psutil
    except ImportError:
        return "Installe psutil pour voir l'état du PC."
    text = (f"Processeur : {psutil.cpu_percent(interval=0.2):.0f} %\n"
            f"Mémoire : {psutil.virtual_memory().percent:.0f} %")
    battery = psutil.sensors_battery()
    return text + (f"\nBatterie : {battery.percent:.0f} %" if battery else "")
