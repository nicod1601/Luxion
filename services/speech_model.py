"""Modèle vocal Vosk : le télécharge, le vérifie et le répare."""
import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from core.config import ROOT

NAME = "vosk-model-small-fr-0.22"
URL = f"https://alphacephei.com/vosk/models/{NAME}.zip"
MODEL_DIR = ROOT / "models" / "fr"


def complete(folder: Path) -> bool:
    """Les fichiers indispensables sont là (un téléchargement coupé en oublie)."""
    return ((folder / "am" / "final.mdl").is_file() and (folder / "conf").is_dir()
            and any((folder / "graph").glob("*")))


def download(target: Path = MODEL_DIR):
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp, "model.zip")
        urllib.request.urlretrieve(URL, archive)
        with zipfile.ZipFile(archive) as package:
            package.extractall(tmp)
        if not complete(Path(tmp, NAME)):
            raise RuntimeError("le modèle téléchargé est incomplet")
        shutil.rmtree(target, ignore_errors=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(Path(tmp, NAME)), str(target))


def readable_path(folder: Path) -> Path:
    """Vosk n'ouvre pas les chemins avec accents sous Windows : on en fait une copie."""
    if str(folder).isascii():
        return folder
    base = os.environ.get("PROGRAMDATA") or tempfile.gettempdir()
    copy = Path(base, "Luxion", "vosk-fr")
    if not complete(copy):
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(folder, copy)
    return copy


def load(factory, status=lambda text: None, folder: Path = MODEL_DIR, fetch=download):
    """Charge le modèle ; s'il est absent ou abîmé, le retélécharge une fois."""
    def attempt():
        return factory(str(readable_path(folder)))

    if complete(folder):
        try:
            return attempt()
        except Exception:
            status("Le modèle vocal est abîmé, je le répare…")
    else:
        status("Il manque le modèle vocal, je le télécharge (environ 40 Mo)…")
    try:
        fetch(folder)
        shutil.rmtree(Path(os.environ.get("PROGRAMDATA") or tempfile.gettempdir(),
                           "Luxion", "vosk-fr"), ignore_errors=True)
        return attempt()
    except OSError as error:
        raise RuntimeError(f"téléchargement du modèle impossible ({error})") from error
    except Exception as error:
        raise RuntimeError(f"modèle vocal illisible dans {folder} ({error})") from error
