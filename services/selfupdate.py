"""Mise à jour de Luxion depuis son dépôt GitHub (git, sans écraser tes changements)."""
import os
import subprocess
import sys
import threading

from PySide6.QtCore import QObject, Signal

from core.config import ROOT


def _run(*command):
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, errors="replace",
                          timeout=600, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def update(install: bool):
    """Renvoie (message, faut-il redémarrer)."""
    try:
        if not (ROOT / ".git").exists():
            return "Ce dossier ne vient pas de « git clone » : je ne peux pas me mettre à jour.", False
        if _run("git", "fetch", "--quiet").returncode:
            return "Je n'arrive pas à joindre GitHub.", False
        count = int(_run("git", "rev-list", "--count", "HEAD..@{u}").stdout.strip())
        if not count:
            return "Je suis déjà à jour.", False
        if not install:
            return "Une nouvelle version est disponible. Dis « mets-toi à jour ».", False
        changed = _run("git", "diff", "--name-only", "HEAD...@{u}").stdout.split()
        if _run("git", "merge", "--ff-only", "@{u}").returncode:
            return "Mise à jour bloquée : des changements sur ce PC entrent en conflit.", False
        if "requirements.txt" in changed and _run(
                sys.executable, "-m", "pip", "install", "-r", "requirements.txt").returncode:
            return "Code mis à jour, mais une dépendance a échoué. Relance installer.bat.", False
        return "Mise à jour terminée, je redémarre.", True
    except FileNotFoundError:
        return "Git n'est pas installé sur ce PC.", False
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return "La mise à jour a échoué.", False


class SelfUpdater(QObject):
    done = Signal(str, bool, bool)  # message, redémarrer, demandé par toi

    def __init__(self):
        super().__init__()
        self.busy = False

    def start(self, install: bool, asked: bool = True):
        if self.busy:
            return
        self.busy = True

        def work():
            message, restart = update(install)
            self.busy = False
            self.done.emit(message, restart, asked)

        threading.Thread(target=work, daemon=True).start()
