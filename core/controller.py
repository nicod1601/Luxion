"""Relie l'interface, les commandes et les services."""
import json
import os
import random
import sys
import time
from datetime import datetime, timedelta

from PySide6.QtCore import QProcess, QStandardPaths, QTimer
from PySide6.QtGui import QCursor, QGuiApplication

from core.aide import suggest
from core.commands import parse
from core.config import DATA_DIR, ROOT
from core.speech import (SLEEP, STOP, clean, find_wake, normalize, speakable, strip_punctuation,
                         words_to_digits)
from core.understand import SAFE, polish, split
from services import (actions, apps, autostart, calc, files, media, reminders, selfupdate, updates,
                      windows)
from services.activity import ActivityTracker
from services.discord import Discord
from services.notes import Notes
from services.presence import BreakWatch, idle_seconds
from services.transcribe import Transcriber
from services.voice import Listener, Speaker
from services.weather import Weather
from ui.cleanup import Cleanup
from ui.command_bar import CommandBar
from ui.panel import Panel
from ui.robot import Robot
from ui.tray import Tray

class Controller:
    def __init__(self, app, config):
        self.app = app
        self.config = config
        self.robot = Robot(config["taille"], config["vitesse"])
        self.tracker = ActivityTracker()
        self.panel = Panel(config["nom"], self.tracker)
        self.weather = Weather()
        self.weather.done.connect(self.say)
        self.bar = CommandBar(config["nom"])  # saisie rapide (clic droit)
        self.search_until = 0.0  # il attend le texte d'une recherche
        self.apps = apps.scan()
        self.panel.set_apps(self.apps)
        self.speaker = Speaker(config["voix"], float(config["debit"]))
        self.last_said = ""
        self.discord = Discord()
        self.discord.done.connect(self.say)
        self.updates = updates.UpdateChecker()
        transcriber = None
        if config["precision"] != "non":
            transcriber = Transcriber(config["precision"], self.apps)
        self.listener = Listener(transcriber, self.is_for_me)
        self.asleep = False
        self.learning = 0  # essais restants pour apprendre « OK Luxion »
        self.calls_file = DATA_DIR / "appels.json"
        try:
            self.calls = json.loads(self.calls_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.calls = []
        self.missed = []  # rappels arrivés pendant la veille
        self.awake_until = 0.0
        self.awake_timer = QTimer(singleShot=True, interval=8000, timeout=self.rest)
        self.tray = Tray(config["nom"], autostart.is_enabled())
        self.notes = Notes()
        self.self_updater = selfupdate.SelfUpdater()
        self.self_updater.done.connect(self.self_updated)
        self.reminders = reminders.Reminders()
        self.reminder_timer = QTimer(interval=1000, timeout=self.ring)
        self.cleanup = Cleanup()
        self.cleanup.finished.connect(self.cleaned)
        self.cleanup.ok.clicked.connect(lambda: self.robot.set_state("efface"))

        self.robot.clicked.connect(self.on_click)
        self.robot.right_clicked.connect(lambda: self.bar.open_near(self.robot))
        self.robot.state_changed.connect(self.panel.set_state)
        self.bar.submitted.connect(self.order)
        self.listener.stop_heard.connect(self.hush)
        self.tray.talk.connect(self.open_panel)
        self.panel.submitted.connect(self.order)
        self.panel.mic.connect(self.listen)
        self.panel.launch.connect(self.launch)
        self.panel.check_updates.connect(self.check_updates)
        self.panel.install_updates.connect(self.install_updates)
        self.panel.windows_update.connect(updates.windows_update)
        self.updates.done.connect(self.show_updates)
        self.listener.heard.connect(self.on_heard)
        self.listener.failed.connect(self.on_voice_error)
        self.listener.finished.connect(self.rest)
        self.speaker.speaking.connect(self.on_speaking)
        app.aboutToQuit.connect(self.stop_voice)
        self.tray.toggle_autostart.connect(autostart.set_enabled)
        self.tray.toggle_watch.connect(self.set_watch)
        self.tray.quit.connect(app.quit)

        self.watch_timer = QTimer(interval=5000, timeout=self.tracker.sample)
        self.breaks = BreakWatch(int(config["rappel_pause_minutes"]))
        self.break_timer = QTimer(interval=60_000, timeout=self.check_break)

    def start(self):
        self.robot.show()
        self.tray.show()
        self.break_timer.start()
        self.reminder_timer.start()
        self.set_watch(self.config["observer_activite"])
        self.say(f"Bonjour ! Je suis {self.config['nom']}.")
        QTimer.singleShot(15_000, lambda: self.self_updater.start(False, asked=False))
        if self.config["ecoute"]:
            self.listener.start()

    def check_break(self):
        if self.breaks.tick(idle_seconds()):
            self.say("Ça fait un moment. Petite pause ?")

    def set_watch(self, enabled: bool):
        self.tray.set_watch_checked(enabled)
        self.watch_timer.start() if enabled else self.watch_timer.stop()

    def say(self, text: str):
        if self.asleep:
            self.missed.append(text)
            return
        self.robot.say(text)
        self.panel.add_line(self.config["nom"], text)
        self.last_said = text
        self.speaker.say(speakable(text))

    def order(self, text: str, voice: bool = False):
        if not voice:  # seul ce que tu écris apparaît dans la discussion
            self.panel.add_line("Toi", text)
        said = clean(text)
        if STOP.search(said):
            self.hush()
        elif SLEEP.search(said):
            self.sleep()
        elif self.asleep:
            if find_wake(said, self.calls) is not None or parse(text).action == "reveiller":
                self.wake_up()
        else:
            # une réponse attendue (recherche, confirmation) est gardée telle quelle
            if time.monotonic() >= self.search_until and not self.cleanup.isVisible():
                text = polish(text)
                for part in split(text):
                    self.execute(part)
            else:
                self.execute(text)

    def is_for_me(self, text: str) -> bool:
        """Décide si la seconde écoute vaut la peine (appelé par le fil audio)."""
        said = clean(text)
        addressed = time.monotonic() < self.awake_until or find_wake(said, self.calls) is not None
        return addressed and not self.learning and not STOP.search(said) and not SLEEP.search(said)

    def open_panel(self):
        self.panel.open_near(self.robot)

    def on_click(self):
        self.wake_up() if self.asleep else self.open_panel()

    def listen(self):
        if self.asleep:
            return
        if not self.listener.isRunning():
            self.listener.start()
        self.attend()

    def attend(self):
        """Attend un ordre pendant 8 secondes."""
        self.awake_until = time.monotonic() + 8
        self.awake_timer.start(8000)
        self.robot.say("Je t'écoute…")
        self.robot.set_state("ecoute")

    def expect(self, seconds: int = 10):
        """Laisse le temps de répondre à une question."""
        self.awake_until = time.monotonic() + seconds
        self.awake_timer.start(seconds * 1000)
        self.rest()

    def rest(self):
        listening = time.monotonic() < self.awake_until
        if self.cleanup.timer.isActive():
            self.robot.set_state("efface")
            return
        self.robot.set_state("veille" if self.asleep else "ecoute" if listening else "calme")

    def on_heard(self, text: str, precise: str = ""):
        said = clean(text)
        if STOP.search(said) or SLEEP.search(said):
            self.order(said, voice=True)
            return
        if self.learning and not self.asleep:
            self.learn(said)
            return
        rest_of_order = find_wake(said, self.calls)
        if rest_of_order is not None:
            said = rest_of_order
            if self.asleep:
                self.wake_up()
            if not said:
                self.attend()
                self.say(random.choice(("Oui ?", "Je t'écoute.", "Dis-moi.")))
                return
        elif self.asleep or time.monotonic() >= self.awake_until:
            if self.config["afficher_entendu"] and not self.asleep:
                self.robot.say(f"J'ai entendu : « {text} »")
            return  # pas adressé à Luxion
        self.awake_until = 0.0
        if precise:  # meilleure transcription de la même phrase
            better = clean(strip_punctuation(precise))
            after = find_wake(better, self.calls)
            if after is not None:
                said = after or said
            elif rest_of_order is None:
                said = better
        self.order(normalize(said), voice=True)
        self.rest()

    def start_learning(self):
        if not self.listener.isRunning():
            self.listener.start()
        self.learning = 3
        self.say("Je vais apprendre ta voix. Répète mon appel trois fois.")

    def learn(self, said: str):
        if not (1 <= len(said.split()) <= 4 and len(said.replace(" ", "")) >= 5):
            self.robot.say("Trop différent. Redis « OK Luxion ».")
            return
        self.calls = [c for c in self.calls if c != said][-8:] + [said]
        self.calls_file.write_text(json.dumps(self.calls, ensure_ascii=False), encoding="utf-8")
        self.learning -= 1
        if self.learning:
            self.robot.say(f"Compris. Encore {self.learning}.")
        else:
            self.say("C'est appris.")

    def install_updates(self):
        if self.asleep:
            return
        if updates.install_all():
            self.say("Je mets à jour tes logiciels.")
        else:
            self.say("La mise à jour n'a pas pu démarrer.")

    def hush(self):
        self.awake_until = self.search_until = 0.0
        self.speaker.stop()
        self.cleanup.cancel()
        if not self.asleep:
            self.robot.say(random.choice(("D'accord.", "Ça marche.", "OK.")))
            self.rest()

    def sleep(self):
        if self.asleep:
            return
        self.cleanup.cancel()
        self.say("Je m'éteins. À plus tard.")
        self.asleep = True
        self.awake_until = self.search_until = 0.0
        self.robot.stay()
        self.panel.hide()
        self.bar.hide()
        self.watch_timer.stop()
        self.break_timer.stop()
        self.robot.set_state("veille")

    def wake_up(self):
        if not self.asleep:
            return
        self.asleep = False
        self.break_timer.start()
        self.set_watch(self.tray.watch.isChecked())
        self.rest()
        missed, self.missed = self.missed, []
        self.say(" ".join(["Me revoilà."] + missed))

    def on_voice_error(self, message: str):
        self.say(message)

    def on_speaking(self, active: bool):
        self.listener.muted = active
        if active and not self.asleep:
            self.robot.set_state("parle")
        else:
            self.rest()

    def stop_voice(self):
        self.listener.requestInterruption()
        self.listener.wait(4000)

    def launch(self, name: str):
        if self.asleep:
            return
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
        self.rest()
        self.panel.report.setPlainText(report)
        self.say("J'ai fini de vérifier. Regarde l'onglet Mises à jour.")

    def self_updated(self, message: str, restart: bool, asked: bool):
        if not asked and "disponible" not in message:
            return  # au démarrage, on ne parle que s'il y a du nouveau
        self.say(message)
        if restart:
            QTimer.singleShot(3000, self.restart)

    def restart(self):
        QProcess.startDetached(sys.executable, [str(ROOT / "main.py"), "--restart"], str(ROOT))
        self.app.quit()

    def propose(self, paths, action, verb, dest):
        if self.cleanup.timer.isActive():
            self.say("J'ai déjà une tâche en cours.")
        elif not paths:
            self.say("Rien trouvé. Donne le nom exact, par exemple : efface test.txt dans bureau.")
        else:
            self.panel.hide()
            self.say(f"{verb} {len(paths)} élément(s) ? Vérifie la liste, puis dis oui ou non.")
            self.robot.bubble.hide()
            self.cleanup.ask(paths, action, verb, dest, self.robot)
            self.expect(30)

    def cleaned(self, report):
        self.rest()
        self.say(report)

    def routine(self, name: str):
        routines = {clean(k): v for k, v in self.config["routines"].items()}
        orders = routines.get(clean(name))
        if not orders:
            self.say("Routine inconnue. Disponibles : " + (", ".join(routines) or "aucune"))
            return
        skipped = []
        for order in orders:
            if parse(order).action in SAFE:
                self.execute(order)
            else:
                skipped.append(order)
        self.say(f"Mode {name} activé." + (f" Ignoré : {', '.join(skipped)}." if skipped else ""))

    def capture(self):
        """Seulement sur demande ; Luxion se cache le temps de la photo."""
        screen = self.robot.screen() or QGuiApplication.primaryScreen()
        hidden = [w for w in (self.robot, self.robot.bubble, self.panel) if w.isVisible()]
        for widget in hidden:
            widget.hide()

        def shoot():
            pictures = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
            folder = os.path.join(pictures, "Luxion")
            path = os.path.join(folder, f"capture-{datetime.now():%Y%m%d-%H%M%S}.png")
            try:
                os.makedirs(folder, exist_ok=True)
                saved = screen.grabWindow(0).save(path)
            except OSError:
                saved = False
            for widget in hidden:
                widget.show()
            self.say("Capture enregistrée dans Images, dossier Luxion." if saved
                     else "La capture a échoué.")

        QTimer.singleShot(300, shoot)

    def ring(self):
        for message in self.reminders.pop_due():
            self.wake_up()
            self.app.beep()
            self.say(f"Rappel : {message}")

    def web_search(self, query: str):
        if query:
            self.say(actions.search(query))
        else:
            self.search_until = time.monotonic() + 30
            self.say("Que dois-je chercher ?")
            self.expect()

    def execute(self, text: str):
        if self.cleanup.isVisible():
            answer = clean(text)
            if answer in ("oui", "confirme", "vas y"):
                self.robot.set_state("efface")
                self.cleanup.start()
                return
            if answer in ("non", "annule", "stop"):
                self.cleanup.cancel()
                return
        cmd = parse(text)
        pending, self.search_until = time.monotonic() < self.search_until, 0.0
        if pending:  # réponse à « Que dois-je chercher ? »
            if clean(text) in ("non", "annule", "rien", "laisse tomber"):
                self.say("D'accord.")
                return
            if cmd.action == "inconnu":
                self.web_search(text)
                return
        if cmd.action == "aide":
            self.open_panel()
            self.panel.show_help(cmd.arg)
            self.say("Voici l'aide. Double-clique sur un ordre pour l'utiliser.")
        elif cmd.action == "venir":
            self.robot.move_to(QCursor.pos())
        elif cmd.action == "aller":
            self.robot.go(cmd.arg.lower())
        elif cmd.action == "rester":
            self.robot.stay()
            self.say("Je ne bouge plus.")
        elif cmd.action == "balade":
            self.robot.wander()
        elif cmd.action == "dormir":
            self.sleep()
        elif cmd.action == "reveiller":
            self.say("Je suis déjà réveillé.")
        elif cmd.action == "ouvrir":
            name = apps.canonical(cmd.arg, self.config["alias"])
            found = apps.find(apps.FULL_NAMES.get(name, name), self.apps)
            if found:
                self.launch(found)
            else:
                self.say(actions.open_target(name))
        elif cmd.action == "installer":
            self.install_updates()
        elif cmd.action == "apprendre":
            self.start_learning()
        elif cmd.action == "maj":
            self.open_panel()
            self.panel.show_updates_tab()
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
            self.web_search(cmd.arg)
        elif cmd.action == "noter":
            self.notes.add(cmd.arg)
            self.say(random.choice(("C'est noté.", "Je garde ça.", "C'est fait.")))
        elif cmd.action == "notes":
            self.say(self.notes.latest())
        elif cmd.action == "rappel":
            due, message = reminders.parse(cmd.arg)
            if due is None:
                self.say("Quand ? Par exemple : rappelle-moi de boire dans 10 min, ou à 18h30.")
            else:
                self.reminders.add(due, message)
                self.say(f"Je te le rappelle le {due:%d/%m à %H:%M} : {message}")
        elif cmd.action in ("maj_luxion", "version"):
            self.say("Je regarde sur GitHub.")
            self.self_updater.start(cmd.action == "maj_luxion")
        elif cmd.action == "rappels":
            self.open_panel()
            self.say(self.reminders.summary())
        elif cmd.action == "sans_rappel":
            self.reminders.clear()
            self.say("Rappels annulés.")
        elif cmd.action == "concentration":
            minutes = min(max(int(cmd.arg or 25), 1), 240)
            self.reminders.add(datetime.now() + timedelta(minutes=minutes), "fais une pause, bravo !")
            self.say(f"Concentration : {minutes} min. Au travail !")
        elif cmd.action in ("effacer", "vider"):
            text = f"tout dans {cmd.arg}" if cmd.action == "vider" else cmd.arg
            self.propose(files.targets(text), files.trash, "Supprimer", "Corbeille")
        elif cmd.action == "ranger":
            where = files.folder(cmd.arg)
            if where:
                self.propose(files.sortable(where), files.sort, "Ranger", "dossiers par type")
            else:
                self.say("Dossiers possibles : " + ", ".join(files.FOLDERS))
        elif cmd.action == "trouver":
            found = files.find(f"*{cmd.arg}*", limit=8)
            self.open_panel()
            self.say("\n".join(map(str, found)) or "Je n'ai rien trouvé.")
        elif cmd.action == "verrouiller":
            try:
                import ctypes
                ctypes.windll.user32.LockWorkStation()
            except (AttributeError, OSError):
                self.say("Impossible de verrouiller.")
        elif cmd.action == "discord_micro":
            self.discord.toggle_mic()
        elif cmd.action == "discord_casque":
            self.discord.toggle_deafen()
        elif cmd.action == "discord_aller":
            self.discord.go_to(cmd.arg)
        elif cmd.action == "discord_message":
            name, message = cmd.arg.split("|", 1)
            self.discord.prepare(name, message[:1].upper() + message[1:])
        elif cmd.action == "afficher":
            window = windows.find(apps.canonical(cmd.arg, self.config["alias"]))
            if not (window and windows.focus(window)):
                self.say(f"Je ne vois pas de fenêtre « {cmd.arg} ».")
        elif cmd.action == "bureau":
            if not windows.show_desktop():
                self.say("Je ne peux pas faire ça ici.")
        elif cmd.action == "repeter":
            if self.last_said:
                self.say(self.last_said)
        elif cmd.action in ("plus_vite", "moins_vite"):
            self.speaker.change_rate(0.15 if cmd.action == "plus_vite" else -0.15)
            self.say("Comme ça ?")
        elif cmd.action == "heure":
            self.say(f"Il est {datetime.now():%H:%M}.")
        elif cmd.action == "date":
            days = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
            now = datetime.now()
            self.say(f"Nous sommes {days[now.weekday()]}, le {now:%d/%m/%Y}.")
        elif cmd.action == "meteo":
            city = cmd.arg.strip("| ") or self.config["ville"]
            if city:
                self.robot.set_state("pense")
                self.weather.ask(city)
            else:
                self.say("Quelle ville ? Dis « météo à … » ou remplis « ville » dans config.json.")
        elif cmd.action == "calcul":
            self.say(calc.compute(cmd.arg))
        elif cmd.action in media.KEYS:
            if not media.press(cmd.action):
                self.say("Je ne peux pas contrôler le son ici.")
        elif cmd.action == "capture":
            self.capture()
        elif cmd.action == "minuteur":
            value = words_to_digits(cmd.arg)
            if value.isdigit() and 0 < int(value) <= 1440:
                self.reminders.add(datetime.now() + timedelta(minutes=int(value)),
                                   "le minuteur est terminé !")
                self.say(f"Minuteur de {value} min lancé.")
            else:
                self.say("Donne une durée, par exemple : minuteur 5 minutes.")
        elif cmd.action == "tableau":
            self.open_panel()
            self.panel.show_dashboard()
        elif cmd.action == "bilan_semaine":
            self.say(self.tracker.summary(days=7))
        elif cmd.action == "routine":
            self.routine(cmd.arg)
        elif cmd.action == "bilan":
            self.say(self.tracker.summary())
        elif cmd.action == "etat":
            self.say(actions.system_status())
        elif cmd.action == "quitter":
            self.app.quit()
        else:
            entry = suggest(cmd.arg)
            if entry:
                self.say(f"Je n'ai pas compris. Essaie : « {entry.usage} ».")
            else:
                self.say("Je n'ai pas compris. Écris « aide » pour voir mes ordres.")
