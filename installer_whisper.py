"""Télécharge une fois le modèle Whisper (environ 500 Mo pour « small »)."""
from core.config import load_config
from services.transcribe import MODELS

size = load_config()["precision"]
if size != "non" and not (MODELS / size / "model.bin").exists():
    from faster_whisper import download_model
    print("Telechargement de Whisper, cela peut prendre plusieurs minutes...")
    download_model(size, output_dir=str(MODELS / size))
