"""Bloc-notes local."""
from datetime import datetime

from core.config import DATA_DIR


class Notes:
    path = DATA_DIR / "notes.txt"

    def add(self, text: str):
        with self.path.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%d/%m %H:%M} - {text}\n")

    def latest(self, count: int = 5) -> str:
        if not self.path.exists():
            return "Aucune note."
        return "\n".join(self.path.read_text(encoding="utf-8").splitlines()[-count:])
