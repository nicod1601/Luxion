"""Télécharge une fois le modèle vocal français (environ 40 Mo)."""
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

NAME = "vosk-model-small-fr-0.22"
URL = f"https://alphacephei.com/vosk/models/{NAME}.zip"
TARGET = Path(__file__).resolve().parent / "models" / "fr"

if not TARGET.exists():
    print("Telechargement du modele vocal...")
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp, "model.zip")
        urllib.request.urlretrieve(URL, archive)
        zipfile.ZipFile(archive).extractall(tmp)
        TARGET.parent.mkdir(exist_ok=True)
        shutil.move(str(Path(tmp, NAME)), str(TARGET))
