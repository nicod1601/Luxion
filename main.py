"""Point d'entrée : assemble les modules et lance l'application."""
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication

from core.config import load_config
from core.controller import Controller


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # reste actif en arrière-plan

    # Une seule instance à la fois
    lock = QLockFile(str(Path(tempfile.gettempdir()) / "compagnon.lock"))
    if not lock.tryLock(15000 if "--restart" in sys.argv else 100):
        return 0

    controller = Controller(app, load_config())
    controller.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
