"""Pilote l'application Discord avec ses raccourcis clavier.

Aucun accès à ton compte ni à ton jeton. Un message ne part qu'après ton « oui »,
et seulement si le titre de Discord montre la bonne conversation.
"""
import os
import re

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QGuiApplication

from services import windows
from services.contacts import norm, parse_title

PROGRAM = "Discord.exe"


class Discord(QObject):
    done = Signal(str, bool)  # message, réussi
    step = Signal(str)

    def __init__(self):
        super().__init__()
        self.busy = False
        self.run_id = 0  # change à chaque annulation

    def toggle_mic(self):
        self._start([("Micro…", lambda: windows.press("ctrl", "shift", "m"))],
                    "J'ai basculé ton micro Discord.", go_back=True)

    def toggle_deafen(self):
        self._start([("Casque…", lambda: windows.press("ctrl", "shift", "d"))],
                    "J'ai basculé le casque Discord.", go_back=True)

    def go_to(self, contact: dict):
        what = {"ami": "la conversation avec", "serveur": "le serveur", "salon": "le salon"}
        self._start(self._open(contact), f"Te voilà sur {what[contact['kind']]} {contact['name']}.")

    def send(self, contact: dict, message: str):
        def check():
            if not self._right_place(contact):
                return ("Message écrit mais pas envoyé : je ne suis pas sûr de la "
                        "conversation. Vérifie, puis appuie sur Entrée.")
            windows.press("enter")

        steps = self._open(contact) + [
            ("J'écris le message…", lambda: windows.press("ctrl", "a")),
            ("J'écris le message…", lambda: self._paste(message)),
            ("J'envoie…", check)]
        self._start(steps, f"Envoyé à {contact['name']}.")

    def cancel(self):
        self.run_id += 1
        self.busy = False

    def _right_place(self, contact) -> bool:
        """Bonne personne, ou bon salon DU bon serveur."""
        shown = parse_title(windows.title(windows.current()))
        if not shown or shown[0] != contact["kind"]:
            return False
        if norm(shown[1]) not in {norm(n) for n in [contact["name"], *contact["aliases"]]}:
            return False
        if contact["kind"] == "salon":
            return bool(contact["server"]) and norm(shown[2]) == norm(contact["server"])
        return True

    def _open(self, contact):
        kind, name = contact["kind"], contact["name"]
        label = f"J'ouvre {name}…"

        def known(ident):
            return bool(re.fullmatch(r"\d{15,22}", ident))

        path = None
        if known(contact["id"]):
            if kind == "ami":
                path = f"@me/{contact['id']}"
            elif kind == "serveur":
                path = contact["id"]
            elif known(contact.get("server_id", "")):
                path = f"{contact['server_id']}/{contact['id']}"
        if path:
            return [(label, lambda: os.startfile(f"discord://-/channels/{path}")),
                    (label, lambda: None)]
        # recherche rapide de Discord : @ personne, * serveur, # salon
        query = {"ami": "@", "serveur": "*", "salon": "#"}[kind] + name
        if kind == "salon" and contact["server"]:
            query += " " + contact["server"]
        return [(label, lambda: windows.press("ctrl", "k")),
                (label, lambda: self._paste(query)),
                (label, lambda: windows.press("enter")),
                (label, lambda: None)]  # laisse la page s'afficher

    def _paste(self, text: str):
        clipboard = QGuiApplication.clipboard()
        before = clipboard.text()
        clipboard.setText(text)
        windows.press("ctrl", "v")
        QTimer.singleShot(500, lambda: clipboard.setText(before))

    def _start(self, steps, success: str, go_back: bool = False):
        if self.busy:
            self.done.emit("Attends, je suis déjà sur Discord.", False)
            return
        window = windows.find("discord")
        if window is None:
            try:
                os.startfile("discord:")
                self.done.emit("J'ouvre Discord. Redemande-moi dans un instant.", False)
            except (OSError, AttributeError):
                self.done.emit("Je ne trouve pas Discord.", False)
            return
        previous = windows.current()
        if not windows.focus(window):
            self.done.emit("Je n'arrive pas à afficher Discord.", False)
            return
        self.busy = True
        self._next(self.run_id, list(steps), success, previous if go_back else None)

    def _next(self, run_id, steps, success, previous):
        def finish(message, ok):
            self.busy = False
            self.done.emit(message, ok)

        def run():
            if run_id != self.run_id:
                return
            if not windows.is_front(PROGRAM):  # jamais de frappe ailleurs
                finish("J'ai arrêté : Discord n'était plus au premier plan.", False)
                return
            if not steps:
                if previous:
                    windows.focus(previous)
                finish(success, True)
                return
            label, action = steps.pop(0)
            self.step.emit(label)
            try:
                problem = action()
            except OSError:
                problem = "Discord n'a pas répondu."
            if problem:
                finish(problem, False)
                return
            self._next(run_id, steps, success, previous)

        QTimer.singleShot(700, run)
