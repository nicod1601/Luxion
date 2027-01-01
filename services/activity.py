"""Temps passé par application, gardé en local (aucune frappe, aucune capture)."""
import json
import os
from datetime import date, timedelta

from core.config import DATA_DIR
from services.presence import idle_seconds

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
        return None if pid == os.getpid() else psutil.Process(pid).name()
    except Exception:  # fenêtre fermée entre-temps, accès refusé...
        return None


class ActivityTracker:
    STEP = 5  # secondes

    def _file(self, day=None):
        return DATA_DIR / f"activite-{day or date.today()}.json"

    def _load(self, day=None) -> dict:
        try:
            return json.loads(self._file(day).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def sample(self):
        if idle_seconds() >= 180:  # absent : ce temps ne compte pas
            return
        app = active_app()
        if app:
            data = self._load()
            data[app] = data.get(app, 0) + self.STEP
            self._file().write_text(json.dumps(data), encoding="utf-8")

    def top(self, days: int = 1, count: int = 5) -> list:
        """(application, secondes) sur les derniers jours, les plus utilisées d'abord."""
        total = {}
        for back in range(days):
            day = date.today() - timedelta(days=back)
            for app, seconds in self._load(day).items():
                total[app] = total.get(app, 0) + seconds
        return sorted(total.items(), key=lambda kv: -kv[1])[:count]

    def summary(self, days: int = 1) -> str:
        top = self.top(days)
        if not top:
            return "Je n'ai encore rien observé."
        title = "Aujourd'hui :" if days == 1 else f"Sur {days} jours :"
        return title + "\n" + "\n".join(f"{n} : {s // 60} min" for n, s in top)
