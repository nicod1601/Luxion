"""Mises à jour des applications avec winget (la vérification n'installe rien)."""
import os

from PySide6.QtCore import QObject, QProcess, Signal


class UpdateChecker(QObject):
    done = Signal(str)

    def __init__(self):
        super().__init__()
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.finished.connect(self._finished)
        self.process.errorOccurred.connect(self._error)

    def check(self):
        if self.process.state() == QProcess.NotRunning:
            self.process.start("winget", ["upgrade", "--include-unknown",
                                          "--accept-source-agreements",
                                          "--disable-interactivity"])

    def _finished(self, *_):
        raw = bytes(self.process.readAll()).decode("utf-8", errors="replace")
        lines = [l.split("\r")[-1].rstrip() for l in raw.replace("\r\n", "\n").split("\n")]
        lines = [l for l in lines if len(l.strip()) > 2 and not set("█▒") & set(l)]
        self.done.emit("\n".join(lines) or "winget n'a rien renvoyé.")

    def _error(self, error):
        if error == QProcess.FailedToStart:
            self.done.emit("winget est introuvable. Installe « App Installer » "
                           "depuis le Microsoft Store.")


def install_all() -> bool:
    """Installe tout sans question. « runas » : une seule autorisation Windows au départ."""
    args = ("/k winget upgrade --all --include-unknown --silent --disable-interactivity "
            "--accept-package-agreements --accept-source-agreements")
    try:
        os.startfile("cmd.exe", "runas", args)
    except (OSError, AttributeError):
        return False
    return True


def windows_update():
    os.startfile("ms-settings:windowsupdate")
