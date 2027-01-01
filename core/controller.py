"""Relie l'interface, les commandes et les services."""
import os

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCursor

from core.commands import parse
from core.speech import after_wake_word, normalize
from services import actions, apps, autostart, updates
from services.activity import ActivityTracker
from services.notes import Notes
from services.voice import Listener, Speaker
from ui.panel import Panel
from ui.robot import Robot
from ui.tray import Tray

AIDE = ("lance <appli> · mises à jour · parle · silence\n"
        "viens · va gauche/droite/haut/bas/centre · reste · balade\n"
        "ouvre <appli ou site> · cherche <texte>\n"
        "note <texte> · notes · rappelle-moi dans 10 min <texte>\n"
        "bilan · état pc · quitte")


class Controller:
    def __init__(self, app, config):
        self.app = app
        self.config = config
        self.robot = Robot(config["taille"], config["vitesse"])
        self.panel = Panel(config["nom"])
        self.apps = apps.scan()
        self.panel.set_apps(self.apps)
        self.speaker = Speaker(config["voix"])
        self.updates = updates.UpdateChecker()
        self.wake = bool(config["mot_reveil"])
        self.listener = Listener(continuous=self.wake)
        self.tray = Tray(config["nom"], autostart.is_enabled())
        self.notes = Notes()
        self.tracker = ActivityTracker()

        self.robot.clicked.connect(self.open_panel)
        self.tray.talk.connect(self.open_panel)
        self.panel.submitted.connect(self.order)
        self.panel.mic.connect(self.listen)
        self.panel.launch.connect(self.launch)
        self.panel.check_updates.connect(self.check_updates)
        self.panel.install_updates.connect(updates.install_all)
        self.panel.windows_update.connect(updates.windows_update)
        self.updates.done.connect(self.show_updates)
        self.listener.heard.connect(self.on_heard)
        self.listener.failed.connect(self.on_voice_error)
        self.listener.finished.connect(lambda: self.robot.set_state("calme"))
        self.speaker.speaking.connect(self.on_speaking)
        app.aboutToQuit.connect(self.stop_voice)
        self.tray.toggle_autostart.connect(autostart.set_enabled)
        self.tray.toggle_watch.connect(self.set_watch)
        self.tray.quit.connect(app.quit)

        self.watch_timer = QTimer(interval=5000, timeout=self.tracker.sample)
        minutes = max(1, int(config["rappel_pause_minutes"]))
        self.break_timer = QTimer(
            interval=minutes * 60_000,
            timeout=lambda: self.say("Ça fait un moment. Petite pause ?"))

    def start(self):
        self.robot.show()
        self.tray.show()
        self.break_timer.start()
        self.set_watch(self.config["observer_activite"])
        self.say(f"Salut ! Je suis {self.config['nom']}. Clique sur moi.")
        if self.wake:
            self.listener.start()

    def set_watch(self, enabled: bool):
        self.tray.set_watch_checked(enabled)
        self.watch_timer.start() if enabled else self.watch_timer.stop()

    def say(self, text: str):
        self.robot.say(text)
        self.panel.add_line(self.config["nom"], text)
        self.speaker.say(text if len(text) < 200 else "Voici le résultat.")

    def order(self, text: str):
        self.panel.add_line("Toi", text)
        self.execute(text)

    def open_panel(self):
        self.panel.open_near(self.robot)

    def listen(self):
        if self.wake:
            self.say(f"Je t'écoute en continu. Commence par « {self.config['nom']} ».")
        elif not self.listener.isRunning():
            self.robot.set_state("ecoute")
            self.listener.start()

    def on_heard(self, text: str):
        if self.wake:
            text = after_wake_word(text, self.config["nom"])
            if text is None:
                return
        if not text.strip():
            self.say("Je n'ai rien entendu." if not self.wake else "Oui ?")
            return
        self.order(normalize(text))

    def on_voice_error(self, message: str):
        self.wake = False
        self.listener.continuous = False
        self.say(message)

    def on_speaking(self, active: bool):
        self.listener.muted = active
        if active:
            self.robot.set_state("parle")
        else:
            self.robot.set_state("ecoute" if self.listener.isRunning() and not self.wake
                                 else "calme")

    def stop_voice(self):
        self.listener.requestInterruption()
        self.listener.wait(4000)

    def launch(self, name: str):
        try:
            os.startfile(self.apps[name])
            self.say(f"Je lance {name}.")
        except (OSError, AttributeError):
            self.say(f"Impossible de lancer {name}.")

    def check_updates(self):
        self.robot.set_state("pense")
        self.panel.report.setPlainText("Recherche en cours…")
        self.updates.check()

    def show_updates(self, report: str):
        self.robot.set_state("calme")
        self.panel.report.setPlainText(report)
        self.say("J'ai fini de vérifier. Regarde l'onglet Mises à jour.")

    def execute(self, text: str):
        cmd = parse(text)
        if cmd.action == "aide":
            self.say(AIDE)
        elif cmd.action == "venir":
            self.robot.move_to(QCursor.pos())
        elif cmd.action == "aller":
            self.robot.go(cmd.arg.lower())
        elif cmd.action == "rester":
            self.robot.stay()
            self.say("Je ne bouge plus.")
        elif cmd.action == "balade":
            self.robot.wander()
        elif cmd.action == "ouvrir":
            found = apps.find(cmd.arg, self.apps)
            if found:
                self.launch(found)
            else:
                self.say(actions.open_target(cmd.arg))
        elif cmd.action == "maj":
            self.open_panel()
            self.panel.tabs.setCurrentIndex(2)
            self.check_updates()
        elif cmd.action == "panneau":
            self.open_panel()
        elif cmd.action == "silence":
            self.speaker.enabled = False
            self.say("Je me tais.")
        elif cmd.action == "parler":
            self.speaker.enabled = True
            self.say("Ma voix est activée.")
        elif cmd.action == "chercher":
            self.say(actions.search(cmd.arg))
        elif cmd.action == "noter":
            self.notes.add(cmd.arg)
            self.say("C'est noté.")
        elif cmd.action == "notes":
            self.say(self.notes.latest())
        elif cmd.action == "rappel":
            minutes, message = cmd.arg.split("|", 1)
            if not 0 < int(minutes) <= 1440:
                self.say("Choisis entre 1 et 1440 minutes.")
                return
            QTimer.singleShot(int(minutes) * 60_000,
                              lambda: self.say(f"Rappel : {message}"))
            self.say(f"Je te le rappelle dans {minutes} min.")
        elif cmd.action == "bilan":
            self.say(self.tracker.summary())
        elif cmd.action == "etat":
            self.say(actions.system_status())
        elif cmd.action == "quitter":
            self.app.quit()
        else:
            self.say("Je n'ai pas compris. Tape « aide ».")
