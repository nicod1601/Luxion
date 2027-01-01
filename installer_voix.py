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

# Voix « Tom » (Piper), environ 64 Mo
VOICE = Path(__file__).resolve().parent / "models" / "voix"
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/tom/medium/"
for name in ("fr_FR-tom-medium.onnx", "fr_FR-tom-medium.onnx.json"):
    if not (VOICE / name).exists():
        print(f"Telechargement de {name}...")
        VOICE.mkdir(parents=True, exist_ok=True)
        part = VOICE / (name + ".part")
        urllib.request.urlretrieve(BASE + name, part)
        part.replace(VOICE / name)
