"""Temps passé par application, gardé en local (aucune frappe, aucune capture)."""
import json
from datetime import date

from core.config import DATA_DIR

try:
    import psutil
    import win32gui
    import win32process
except ImportError:
    win32gui = None


def active_app():
    if win32gui is None:
        return None
    try:
        window = win32gui.GetForegroundWindow()
        _, pid = win32process.GetWindowThreadProcessId(window)
        return psutil.Process(pid).name()
    except Exception:  # fenêtre fermée entre-temps, accès refusé...
        return None


class ActivityTracker:
    STEP = 5  # secondes

    def _file(self):
        return DATA_DIR / f"activite-{date.today()}.json"

    def _load(self) -> dict:
        try:
            return json.loads(self._file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def sample(self):
        app = active_app()
        if app:
            data = self._load()
            data[app] = data.get(app, 0) + self.STEP
            self._file().write_text(json.dumps(data), encoding="utf-8")

    def summary(self) -> str:
        data = self._load()
        if not data:
            return "Je n'ai encore rien observé aujourd'hui."
        top = sorted(data.items(), key=lambda kv: -kv[1])[:5]
        return "Aujourd'hui :\n" + "\n".join(f"{n} : {s // 60} min" for n, s in top)
