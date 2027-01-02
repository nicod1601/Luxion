"""Chargement des réglages."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DEFAULTS = {"nom": "Luxion", "taille": 150, "vitesse": 6, "voix": True, "ecoute": True, "alias": {}, "afficher_entendu": False,
            "observer_activite": True, "ville": "", "ia": True, "ia_modele": "", "lenteur_discord": 1.0, "precision": "small", "debit": 1.0, "routines": {}, "rappel_pause_minutes": 60,
            "voix_moteur": "locale", "voix_nom": "fr-FR-RemyMultilingualNeural", "dossiers_applis": []}


def load_config() -> dict:
    DATA_DIR.mkdir(exist_ok=True)
    try:
        user = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        user = {}
    return {**DEFAULTS, **user}
