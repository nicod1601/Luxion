"""Installe Ollama (l'IA locale, gratuite) et un modèle adapté à ce PC.

Appelé par installer.bat. Relançable sans risque : ce qui est déjà là est gardé.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from core.config import load_config
from services.ai import SERVER, installed_models

SETUP = "https://ollama.com/download/OllamaSetup.exe"
# modèle -> taille du téléchargement en Go
SIZES = {"qwen3.5:2b": 2.7, "qwen3.5:4b": 3.4, "qwen3.5:9b": 6.6}


def choose_model(ram_gb: float, vram_gb: float) -> str:
    """Le plus capable qui reste rapide : le 9b seulement avec une bonne carte graphique."""
    if ram_gb < 7:
        return "qwen3.5:2b"
    if ram_gb >= 15 and vram_gb >= 7.5:
        return "qwen3.5:9b"
    return "qwen3.5:4b"


def graphics_memory() -> float:
    """Mémoire de la carte NVIDIA en Go ; 0 si on ne sait pas (le 4b convient alors)."""
    try:
        done = subprocess.run(["nvidia-smi", "--query-gpu=memory.total",
                               "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=20)
        return max(int(line) for line in done.stdout.split()) / 1024
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def find_ollama():
    """Juste après l'installation, le PATH de cette fenêtre ne le connaît pas encore."""
    found = shutil.which("ollama")
    if found:
        return found
    local = os.environ.get("LOCALAPPDATA")
    path = Path(local, "Programs/Ollama/ollama.exe") if local else None
    return str(path) if path and path.is_file() else None


def install_ollama():
    if shutil.which("winget"):
        print("Installation d'Ollama avec winget...")
        subprocess.run(["winget", "install", "-e", "--id", "Ollama.Ollama",
                        "--accept-source-agreements", "--accept-package-agreements"])
        if find_ollama():
            return
    print("Telechargement de l'installateur officiel d'Ollama (plus d'1 Go)...")
    setup = Path(tempfile.mkdtemp()) / "OllamaSetup.exe"
    urllib.request.urlretrieve(SETUP, setup)
    subprocess.run([str(setup)])


def running() -> bool:
    try:
        installed_models()
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def start_server(program: str) -> bool:
    if running():
        return True
    subprocess.Popen([program, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(30):
        time.sleep(1)
        if running():
            return True
    return False


def main() -> int:
    config = load_config()
    if not config["ia"]:
        print("IA coupee dans config.json : Ollama n'est pas installe.")
        return 0
    import psutil
    model = config["ia_modele"] or choose_model(psutil.virtual_memory().total / 1024 ** 3,
                                                 graphics_memory())
    program = find_ollama()
    need = SIZES.get(model, 7) + (0 if program else 6)  # l'appli prend aussi de la place
    free = shutil.disk_usage(Path.home()).free / 1024 ** 3
    if not (running() and model in installed_models()) and free < need:
        print(f"Il faut environ {need:.0f} Go libres, il en reste {free:.0f}. IA non installee.")
        return 1
    if not program:
        install_ollama()
        program = find_ollama()
    if not program or not start_server(program):
        print(f"Ollama ne repond pas sur {SERVER}. Lance-le, puis relance installer.bat.")
        return 1
    if model in installed_models():
        print(f"IA locale prete ({model}).")
        return 0
    print(f"Telechargement du modele {model} (environ {SIZES.get(model, '?')} Go)...")
    if subprocess.run([program, "pull", model]).returncode:
        print("Telechargement interrompu : relance installer.bat pour reprendre.")
        return 1
    print(f"IA locale prete ({model}).")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        print(f"Installation de l'IA impossible : {error}")
        sys.exit(1)
