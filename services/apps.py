"""Applications installées (raccourcis du menu Démarrer)."""
import difflib
import os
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
