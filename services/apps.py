"""Applications installées (raccourcis du menu Démarrer)."""
import difflib
import os
import re
import unicodedata
from pathlib import Path


def scan() -> dict:
    found = {}
    for env in ("PROGRAMDATA", "APPDATA"):
        base = os.environ.get(env)
        if not base:
            continue
        for link in Path(base, "Microsoft/Windows/Start Menu/Programs").rglob("*.lnk"):
            if "uninstall" not in link.stem.lower() and "désinstall" not in link.stem.lower():
                found[link.stem] = str(link)
    return dict(sorted(found.items(), key=lambda kv: kv[0].lower()))


def find(name: str, apps: dict):
    low = {k.lower(): k for k in apps}
    name = name.lower().strip()
    if name in low:
        return low[name]
    inside = [v for k, v in low.items() if len(name) >= 3 and name in k]
    if inside:
        return min(inside, key=len)
    close = difflib.get_close_matches(name, low, n=1, cutoff=0.75)
    return low[close[0]] if close else None


# Différentes façons de dire la même application (comparées sans espaces ni accents)
ALIASES = {
    "vscode": "vscode vs code vesecode visualstudiocode visualcode vecode cote vscote",
    "chrome": "chrome googlechrome crome",
    "edge": "edge microsoftedge",
    "calculatrice": "calculatrice calculette",
    "explorateur": "explorateur explorateurdefichiers fichiers",
    "bloc-notes": "blocnotes blocnote notepad",
    "discord": "discord discorde",
    "terminal": "terminal invitedecommande",
}
FULL_NAMES = {"vscode": "visual studio code", "chrome": "google chrome", "edge": "microsoft edge"}


def _compact(text: str) -> str:
    plain = unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", plain)


def canonical(spoken: str, extra: dict | None = None) -> str:
    spoken = re.sub(r"^(?:le |la |les |l'|l |mon |ma )", "", spoken.lower().strip())
    key = _compact(spoken)
    for said, target in (extra or {}).items():
        if _compact(said) == key:
            return target
    if key == "code":
        return "vscode"
    for name, variants in ALIASES.items():
        if key in variants.split() or key == _compact(name):
            return name
    return spoken
