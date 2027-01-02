"""Télécharge une fois le modèle vocal français (environ 40 Mo)."""
import urllib.request
from pathlib import Path

from services.speech_model import MODEL_DIR, complete, download

if not complete(MODEL_DIR):
    print("Telechargement du modele vocal...")
    download()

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
