"""Icône près de l'horloge."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon


def _icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setBrush(QColor("#4fd1c5"))
    p.drawRoundedRect(8, 8, 48, 48, 18, 18)
    p.end()
    return QIcon(pix)


class Tray(QSystemTrayIcon):
    talk = Signal()
    quit = Signal()
    toggle_autostart = Signal(bool)
    toggle_watch = Signal(bool)
    choose_picture = Signal()
    reset_picture = Signal()
    add_app = Signal()
    voice = Signal(str)

    def __init__(self, name: str, autostart_on: bool):
        super().__init__(_icon())
        self.setToolTip(name)
        self.menu = QMenu()
        self.menu.addAction("Donner un ordre", self.talk.emit)
        self.watch = self._check("Observer mon activité", False, self.toggle_watch)
        self._check("Lancer au démarrage", autostart_on, self.toggle_autostart)
        self.menu.addSeparator()
        self.menu.addAction("Changer son apparence…", self.choose_picture.emit)
        self.menu.addAction("Reprendre le drone d'origine", self.reset_picture.emit)
        voices = self.menu.addMenu("Voix")
        for label, mode in (("Naturelle (en ligne, Microsoft)", "naturelle"),
                            ("Locale (Tom, sur ce PC)", "locale"), ("Windows", "windows")):
            voices.addAction(label, lambda m=mode: self.voice.emit(m))
        self.menu.addAction("Ajouter une application…", self.add_app.emit)
        self.menu.addSeparator()
        self.menu.addAction("Quitter", self.quit.emit)
        self.setContextMenu(self.menu)

    def _check(self, label, checked, signal) -> QAction:
        action = QAction(label, self.menu, checkable=True)
        action.setChecked(checked)
        action.triggered.connect(signal.emit)
        self.menu.addAction(action)
        return action

    def set_picture(self, pixmap):
        self.setIcon(QIcon(pixmap) if pixmap else _icon())

    def set_watch_checked(self, value: bool):
        self.watch.setChecked(value)
