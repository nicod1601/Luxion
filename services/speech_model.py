"""Modèle vocal Vosk : le trouve, ou le télécharge dans un dossier neuf.

Rien n'est supprimé ni déplacé dans un dossier existant : Windows peut refuser
(droits administrateur, antivirus, fichier ouvert).
"""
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
    try:
        return ((folder / "am" / "final.mdl").is_file() and (folder / "conf").is_dir()
                and any((folder / "graph").glob("*")))
    except OSError:  # accès refusé
        return False


def storage() -> Path:
    """Dossier à toi, sans accents (Vosk ne les lit pas sous Windows)."""
    for name in ("LOCALAPPDATA", "PROGRAMDATA"):
        base = os.environ.get(name)
        if base and base.isascii():
            return Path(base, "Luxion")
    return Path(tempfile.gettempdir(), "Luxion")


def found(folder: Path = MODEL_DIR, base: Path | None = None) -> list:
    """Les modèles déjà présents, y compris rangés un niveau trop bas."""
    base = base or storage()
    places = [folder]
    for parent, pattern in ((folder, "*"), (base, "vosk-*/*")):
        try:
            places += sorted(parent.glob(pattern), reverse=True)
        except OSError:
            pass
    return [p for p in places if complete(p)]


def _fresh(base: Path) -> Path:
    base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="vosk-", dir=base))


def download(base: Path | None = None) -> Path:
    """Télécharge et décompresse directement à la destination finale."""
    target = _fresh(base or storage())
    archive = target / "model.zip"
    urllib.request.urlretrieve(URL, archive)
    with zipfile.ZipFile(archive) as package:
        package.extractall(target)
    archive.unlink(missing_ok=True)
    if not complete(target / NAME):
        raise RuntimeError("le modèle téléchargé est incomplet")
    return target / NAME


def readable_path(folder: Path, base: Path | None = None) -> Path:
    if str(folder).isascii():
        return folder
    copy = _fresh(base or storage()) / NAME
    shutil.copytree(folder, copy)
    return copy


def load(factory, status=lambda text: None, folder: Path = MODEL_DIR, fetch=download,
         base: Path | None = None):
    """Charge le premier modèle qui marche, sinon en télécharge un neuf."""
    base = base or storage()
    models = found(folder, base)
    for model in models:
        try:
            return factory(str(readable_path(model, base)))
        except Exception as error:
            print(f"Modèle illisible {model} : {error}")
    status("Le modèle vocal est abîmé, je le répare (environ 40 Mo)…" if models else
           "Il manque le modèle vocal, je le télécharge (environ 40 Mo)…")
    try:
        model = fetch(base)
    except (OSError, zipfile.BadZipFile) as error:
        raise RuntimeError(f"téléchargement du modèle impossible ({error})") from error
    try:
        return factory(str(readable_path(model, base)))
    except Exception as error:
        raise RuntimeError(f"modèle vocal illisible dans {model} ({error})") from error
