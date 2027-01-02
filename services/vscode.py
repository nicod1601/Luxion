"""Aide pour VS Code : projets récents, raccourcis de l'éditeur et git.

Les touches ne partent que si VS Code est la fenêtre affichée (voir le contrôleur).
"""
import json
import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlparse

from services import apps

PROGRAMS = ("code.exe", "code - insiders.exe", "vscodium.exe")

# nom -> suite de raccourcis. Lettres seulement : les symboles changent selon le clavier.
KEYS = {
    "enregistrer": [("ctrl", "k"), ("s",)],  # tout enregistrer
    "formater": [("shift", "alt", "f")],
    "terminal": [("ctrl", "j")],  # affiche ou masque le panneau du bas
    "executer": [("f5",)],
    "commenter": [("ctrl", "k"), ("ctrl", "c")],
    "decommenter": [("ctrl", "k"), ("ctrl", "u")],
    "nouveau": [("ctrl", "n")],
    "fermer_onglet": [("ctrl", "w")],
}
# nom -> raccourci qui ouvre une zone de saisie, puis on colle le texte
PROMPTS = {"chercher": ("ctrl", "shift", "f"), "fichier": ("ctrl", "p"), "ligne": ("ctrl", "g")}


def _storage(env=os.environ) -> list:
    base = env.get("APPDATA")
    if not base:
        return []
    return [Path(base, name, "User/workspaceStorage")
            for name in ("Code", "Code - Insiders", "VSCodium")]


def uri_to_path(uri: str):
    """« file:///c%3A/Dev/projet » -> chemin ; None pour un dossier distant."""
    parsed = urlparse(uri)
    if parsed.scheme != "file":
        return None
    path = unquote(parsed.path)
    if len(path) > 2 and path[0] == "/" and path[2] == ":":
        path = path[1:]
    if parsed.netloc:  # partage réseau
        path = f"//{parsed.netloc}{path}"
    return Path(path)


def projects(storage=None) -> list:
    """Dossiers ouverts dans VS Code, le plus récent d'abord."""
    found = []
    for base in _storage() if storage is None else storage:
        for file in Path(base).glob("*/workspace.json"):
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
                path = uri_to_path(data.get("folder") or data.get("workspace") or "")
                if path and path.exists():
                    # la base de VS Code dit quand le projet a servi pour la dernière fois
                    state = file.with_name("state.vscdb")
                    found.append(((state if state.exists() else file).stat().st_mtime, path))
            except (OSError, ValueError, AttributeError):
                continue
    return list(dict.fromkeys(path for _, path in sorted(found, key=lambda f: -f[0])))


def name_of(path: Path) -> str:
    return path.stem if path.suffix == ".code-workspace" else path.name


def find_project(name: str, known: list):
    """Le projet le plus proche du nom dit ; le plus récent en cas d'égalité."""
    by_name = {}
    for path in known:
        by_name.setdefault(name_of(path), path)
    recent = {n: len(by_name) - i for i, n in enumerate(by_name)}
    found = apps.find(name, by_name, recent)
    return by_name[found] if found else None


def current_project(window_title: str, known: list):
    """Projet affiché d'après le titre « fichier - projet - Visual Studio Code »."""
    parts = [p.strip() for p in window_title.split(" - ")]
    for part in reversed(parts[:-1]):
        for path in known:
            if part.removesuffix(" (espace de travail)").removesuffix(" (Workspace)") == name_of(path):
                return path
    return None


def executable():
    """Code.exe de préférence : un « .cmd » passerait les noms de dossiers à l'invite."""
    candidates = [Path(os.environ[key], sub, "Code.exe") for key, sub in (
        ("LOCALAPPDATA", "Programs/Microsoft VS Code"), ("PROGRAMFILES", "Microsoft VS Code"))
        if os.environ.get(key)]
    launcher = shutil.which("code")
    if launcher:
        candidates.append(Path(launcher).resolve().parent.parent / "Code.exe")
        if os.name != "nt":
            candidates.append(Path(launcher))
    return next((str(c) for c in candidates if c.is_file()), None)


def open_project(path: Path) -> bool:
    program = executable()
    if not program:
        return False
    try:
        subprocess.Popen([program, str(path)])
        return True
    except OSError:
        return False


def _git(folder: Path, *args, timeout=60):
    return subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def changes(folder: Path):
    """(branche, fichiers modifiés) ou None si ce n'est pas un dépôt git."""
    try:
        done = _git(folder, "status", "--porcelain", "--branch", "--untracked-files=all")
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode:
        return None
    lines = done.stdout.splitlines()
    branch = lines[0][3:].split("...")[0].removeprefix("No commits yet on ") if lines else "?"
    return branch, [line[3:].strip('"') for line in lines[1:]]


def status(folder: Path) -> str:
    result = changes(folder)
    if result is None:
        return f"{name_of(folder)} n'est pas un dépôt git (ou git n'est pas installé)."
    branch, files = result
    if not files:
        return f"{name_of(folder)}, branche {branch} : rien à enregistrer."
    more = f"\n… et {len(files) - 8} autres" if len(files) > 8 else ""
    return (f"{name_of(folder)}, branche {branch} : {len(files)} fichier(s) modifié(s).\n"
            + "\n".join(files[:8]) + more)


def commit(folder: Path, message: str) -> str:
    """Enregistre tous les changements. Rien n'est envoyé en ligne."""
    try:
        added = _git(folder, "add", "--all")
        done = _git(folder, "commit", "-m", message) if not added.returncode else added
    except (OSError, subprocess.SubprocessError):
        return "Git n'a pas répondu."
    if done.returncode:
        reason = (done.stderr or done.stdout).strip().splitlines()
        return "Git a refusé : " + (reason[0] if reason else "raison inconnue")
    return "C'est enregistré dans git. Rien n'est envoyé en ligne."
