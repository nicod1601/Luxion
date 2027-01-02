"""Pilote l'application Discord avec ses raccourcis clavier.

Aucun accès à ton compte ni à ton jeton. Un message ne part qu'après ton « oui »,
et seulement si le titre de Discord montre la bonne conversation.
"""
import os
import re
import time

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QGuiApplication

from services import windows
from services.contacts import norm, parse_title

PROGRAM = "Discord.exe"


class Discord(QObject):
    done = Signal(str, bool)  # message, réussi
    step = Signal(str)

    def __init__(self, slowness: float = 1.0):
        super().__init__()
        self.slowness = max(0.5, slowness)  # plus grand sur un PC lent
        self.busy = False
        self.run_id = 0  # change à chaque annulation
        self.saved_clipboard = None

    def toggle_mic(self):
        self._start(lambda: [self._step("Micro…", lambda: windows.press("ctrl", "shift", "m"))],
                    "J'ai basculé ton micro Discord.", go_back=True)

    def toggle_deafen(self):
        self._start(lambda: [self._step("Casque…", lambda: windows.press("ctrl", "shift", "d"))],
                    "J'ai basculé le casque Discord.", go_back=True)

    def go_to(self, contact: dict):
        what = {"ami": "la conversation avec", "serveur": "le serveur", "salon": "le salon"}
        self._start(lambda: self._open(contact),
                    f"Te voilà sur {what[contact['kind']]} {contact['name']}.")

    def send(self, contact: dict, message: str):
        def check():
            if not self._right_place(contact):
                return ("Message écrit mais pas envoyé : je ne suis pas sûr de la "
                        "conversation. Vérifie, puis appuie sur Entrée.")
            windows.press("enter")

        def steps():
            return self._open(contact) + [
                self._step("J'écris le message…", lambda: windows.press("ctrl", "a"), 80),
                self._step("J'écris le message…", lambda: self._paste(message), 200),
                self._step("J'envoie…", check, 200)]

        self._start(steps, f"Envoyé à {contact['name']}.", go_back=True)

    def cancel(self):
        self.run_id += 1
        self._finish_clipboard()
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

    @staticmethod
    def _step(label, action, pause=250, until=None, limit=0):
        """Action, petite pause, puis attente de « until » (au plus « limit » ms)."""
        return label, action, pause, until, limit

    def _open(self, contact):
        kind, name = contact["kind"], contact["name"]
        label = f"J'ouvre {name}…"
        if kind != "serveur" and self._right_place(contact):
            return []  # déjà dessus : rien à ouvrir

        def known(ident):
            return bool(re.fullmatch(r"\d{15,22}", ident))

        # un serveur n'a pas de titre vérifiable : simple pause
        arrived = None if kind == "serveur" else lambda: self._right_place(contact)
        pause, limit = (700, 0) if kind == "serveur" else (150, 3000)
        path = None
        if known(contact["id"]):
            if kind == "ami":
                path = f"@me/{contact['id']}"
            elif kind == "serveur":
                path = contact["id"]
            elif known(contact.get("server_id", "")):
                path = f"{contact['server_id']}/{contact['id']}"
        if path:
            link = f"discord://-/channels/{path}"
            return [self._step(label, lambda: os.startfile(link), pause, arrived, limit)]
        # recherche rapide de Discord : @ personne, * serveur, # salon
        query = {"ami": "@", "serveur": "*", "salon": "#"}[kind] + name
        if kind == "salon" and contact["server"]:
            query += " " + contact["server"]
        return [self._step(label, lambda: windows.press("ctrl", "k"), 250),
                self._step(label, lambda: self._paste(query), 450),
                self._step(label, lambda: windows.press("enter"), pause, arrived, limit)]

    def _paste(self, text: str):
        clipboard = QGuiApplication.clipboard()
        if self.saved_clipboard is None:
            self.saved_clipboard = clipboard.text()
        clipboard.setText(text)
        windows.press("ctrl", "v")

    def _finish_clipboard(self):
        """Rend ton presse-papiers, une seule fois, quand le dernier collage est fait."""
        before, self.saved_clipboard = self.saved_clipboard, None
        if before is not None:
            QTimer.singleShot(400, lambda: QGuiApplication.clipboard().setText(before))

    def _start(self, steps, success: str, go_back: bool = False):
        if self.busy:
            self.done.emit("Attends, je suis déjà sur Discord.", False)
            return
        previous = windows.current()
        self.busy = True
        window = windows.find("discord")
        if window is not None:
            self._begin(self.run_id, window, steps, success, previous if go_back else None)
            return
        try:
            os.startfile("discord:")
        except (OSError, AttributeError):
            self.busy = False
            self.done.emit("Je ne trouve pas Discord.", False)
            return
        self.step.emit("J'ouvre Discord…")
        self._wait_window(self.run_id, steps, success, time.monotonic() + 25)

    def _wait_window(self, run_id, steps, success, deadline):
        if run_id != self.run_id:
            return
        window = windows.find("discord")
        # la petite fenêtre « Discord Updater » ne compte pas
        if window is not None and "updater" not in windows.title(window).lower():
            QTimer.singleShot(int(2000 * self.slowness),
                              lambda: self._begin(run_id, window, steps, success, None))
        elif time.monotonic() > deadline:
            self.busy = False
            self.done.emit("Discord met trop de temps à s'ouvrir.", False)
        else:
            QTimer.singleShot(500, lambda: self._wait_window(run_id, steps, success, deadline))

    def _begin(self, run_id, window, steps, success, previous):
        if run_id != self.run_id:
            return
        if not windows.focus(window):
            self.busy = False
            self.done.emit("Je n'arrive pas à afficher Discord.", False)
            return
        QTimer.singleShot(int(150 * self.slowness),
                          lambda: self._next(run_id, steps(), success, previous))

    def _finish(self, message: str, ok: bool):
        self._finish_clipboard()
        self.busy = False
        self.done.emit(message, ok)

    def _next(self, run_id, steps, success, previous):
        if run_id != self.run_id:
            return
        if not windows.is_front(PROGRAM):  # jamais de frappe ailleurs
            self._finish("J'ai arrêté : Discord n'était plus au premier plan.", False)
            return
        if not steps:
            if previous and previous != windows.current():
                windows.focus(previous)  # retour à ce que tu faisais
            self._finish(success, True)
            return
        label, action, pause, until, limit = steps.pop(0)
        self.step.emit(label)
        try:
            problem = action()
        except OSError:
            problem = "Discord n'a pas répondu."
        if problem:
            self._finish(problem, False)
            return
        deadline = time.monotonic() + (pause + limit) * self.slowness / 1000

        def wait():
            if run_id != self.run_id:
                return
            if until is None or until() or time.monotonic() >= deadline:
                self._next(run_id, steps, success, previous)
            else:
                QTimer.singleShot(50, wait)

        QTimer.singleShot(int(pause * self.slowness), wait)
