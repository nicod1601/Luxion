"""Pilote l'application Discord avec ses raccourcis clavier.

Aucun accès à ton compte ni à ton jeton. Un message est seulement préparé :
c'est toi qui appuies sur Entrée.
"""
import os
import re

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QGuiApplication

from services import windows

PROGRAM = "Discord.exe"


class Discord(QObject):
    done = Signal(str)

    def __init__(self):
        super().__init__()
        self.busy = False

    def toggle_mic(self):
        self._start([lambda: windows.press("ctrl", "shift", "m")],
                    "J'ai basculé ton micro Discord.", go_back=True)

    def toggle_deafen(self):
        self._start([lambda: windows.press("ctrl", "shift", "d")],
                    "J'ai basculé le casque Discord.", go_back=True)

    def go_to(self, name: str):
        name = re.sub(r"^(?:le |la )?(?:salon |canal |conversation (?:de |avec )?)", "", name)
        self._start(self._switch(name), f"Je t'emmène vers {name}.")

    def prepare(self, name: str, message: str):
        self._start(self._switch(name) + [lambda: self._paste(message)],
                    "Message préparé. Vérifie le destinataire, puis appuie sur Entrée.")

    def _switch(self, name):
        return [lambda: windows.press("ctrl", "k"), lambda: self._paste(name),
                lambda: windows.press("enter")]

    def _paste(self, text: str):
        clipboard = QGuiApplication.clipboard()
        before = clipboard.text()
        clipboard.setText(text)
        windows.press("ctrl", "v")
        QTimer.singleShot(500, lambda: clipboard.setText(before))

    def _start(self, steps, success: str, go_back: bool = False):
        if self.busy:
            self.done.emit("Attends, je suis déjà sur Discord.")
            return
        window = windows.find("discord")
        if window is None:
            try:
                os.startfile("discord:")
                self.done.emit("J'ouvre Discord. Redemande-moi dans un instant.")
            except (OSError, AttributeError):
                self.done.emit("Je ne trouve pas Discord.")
            return
        previous = windows.current()
        if not windows.focus(window):
            self.done.emit("Je n'arrive pas à afficher Discord.")
            return
        self.busy = True
        self._next(list(steps), success, previous if go_back else None)

    def _next(self, steps, success, previous):
        def run():
            if not windows.is_front(PROGRAM):  # jamais de frappe ailleurs
                self.busy = False
                self.done.emit("J'ai arrêté : Discord n'était plus au premier plan.")
                return
            if steps:
                steps.pop(0)()
                self._next(steps, success, previous)
                return
            if previous:
                windows.focus(previous)
            self.busy = False
            self.done.emit(success)

        QTimer.singleShot(600, run)
