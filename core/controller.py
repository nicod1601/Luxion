"""Relie l'interface, les commandes et les services."""
import json
import os
import random
import re
import sys
import time
from datetime import datetime, timedelta

from PySide6.QtCore import QProcess, QStandardPaths, QTimer
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QFileDialog

from core.aide import suggest
from core.commands import parse
from core.config import DATA_DIR, ROOT
from core.editor import PROMPTS, SHORTCUTS, Editor
from core.intent import Memory, chat, teaching
from core.speech import (SLEEP, STOP, clean, find_wake, normalize, speakable, strip_punctuation,
                         words_to_digits)
from core.understand import ASK_FIRST, SAFE, polish, resolve, split
from services import (actions, apps, autostart, calc, files, media, power, reminders, selfupdate,
                      updates, windows)
from services.activity import ActivityTracker
from services.ai import Assistant
from services.contacts import Contacts, parse_target
from services.discord import Discord
from services.notes import Notes
from services.presence import BreakWatch, idle_seconds
from services.transcribe import Transcriber
from services.voice import Listener, Speaker, microphones
from services.weather import Weather
from ui import avatar
from ui.cleanup import Cleanup
from ui.command_bar import CommandBar
from ui.confirm import Confirm
from ui.panel import Panel
from ui.robot import Robot
from ui.tray import Tray

# action -> animation
EFFECTS = {"ouvrir": "lancer", "chercher": "chercher", "trouver": "chercher", "meteo": "meteo",
           "plus_fort": "son", "moins_fort": "son", "muet": "son", "lecture": "musique",
           "suivant": "musique", "precedent": "musique", "capture": "photo", "noter": "ecrire",
           "taper": "ecrire", "rappel": "rappel", "minuteur": "rappel", "concentration": "rappel",
           "placer": "fenetre", "agrandir": "fenetre", "reduire": "fenetre", "bureau": "fenetre",
           "afficher": "fenetre", "fermer": "fenetre", "calcul": "reflexion", "etat": "reflexion",
           "maj": "reflexion", "installer": "reflexion", "discord_micro": "micro",
           "discord_casque": "son", "discord_message": "message", "discord_aller": "message",
           "composer": "message", "ranger": "fichier", "effacer": "fichier", "vider": "fichier",
           "eteindre": "energie", "redemarrer": "energie", "veille_pc": "energie",
           "actualiser_applis": "chercher", "vs_ouvrir": "lancer", "vs_chercher": "chercher",
           "vs_fichier": "chercher", "vs_expliquer": "reflexion", "vs_erreur": "chercher",
           "vs_commit": "ecrire", "vs_formater": "ecrire", "vs_commenter": "ecrire"}
EDITOR_ORDERS = {*SHORTCUTS, *PROMPTS, "vs_projets", "vs_ouvrir", "vs_git", "vs_commit",
                 "vs_expliquer", "vs_erreur"}
PICTURE = DATA_DIR / "apparence.png"


class Controller:
    def __init__(self, app, config):
        self.app = app
        self.config = config
        self.robot = Robot(config["taille"], config["vitesse"])
        self.tracker = ActivityTracker()
        self.contacts = Contacts()
        self.panel = Panel(config["nom"], self.tracker, self.contacts)
        self.confirm = Confirm()
        self.weather = Weather()
        self.weather.done.connect(self.say)
        self.bar = CommandBar(config["nom"])  # saisie rapide (clic droit)
        self.search_until = 0.0  # il attend le texte d'une recherche
        desktops = [files.FOLDERS["bureau"]]
        if os.environ.get("PUBLIC"):
            desktops.append(os.path.join(os.environ["PUBLIC"], "Desktop"))
        self.library = apps.Library(DATA_DIR, desktops, config["dossiers_applis"])
        self.apps = self.library.apps  # la dernière analyse, disponible tout de suite
        self.pending_app = None  # demandée avant d'être connue
        self.panel.set_apps(self.apps)
        self.settings_file = DATA_DIR / "reglages.json"
        try:
            settings = json.loads(self.settings_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            settings = {}
        self.speaker = Speaker(config["voix"], float(config["debit"]),
                               settings.get("voix_moteur", config["voix_moteur"]), config["voix_nom"])
        self.speaker.notice.connect(self.robot.say)
        self.last_said = ""
        self.memory = Memory()
        self.assistant = Assistant(config["ia_modele"])
        self.assistant.done.connect(self.ai_answer)
        self.editor = Editor(self)
        self.assistant.explained.connect(self.editor.explained)
        self.order_number = 0  # une réponse de l'IA arrivée trop tard est ignorée
        self.discord = Discord(float(config["lenteur_discord"]))
        self.discord.done.connect(self.discord_done)
        self.discord.step.connect(self.show_step)
        self.panel.contacts.send.connect(self.send_now)
        self.panel.contacts.open.connect(self.discord.go_to)
        self.panel.contacts.imported.connect(self.say)
        self.confirm.closed.connect(self.confirm_closed)
        self.updates = updates.UpdateChecker()
        transcriber = None
        if config["precision"] != "non":
            names = [c["name"] for c in sorted(self.contacts.items, key=lambda c: -c["uses"])[:20]]
            transcriber = Transcriber(config["precision"], names + self.library.favorites())
        self.transcriber, self.contact_names = transcriber, names if transcriber else []
        self.listener = Listener(transcriber, self.is_for_me)
        self.mic_file = DATA_DIR / "micro.txt"
        try:
            self.listener.device = self.mic_file.read_text(encoding="utf-8").strip()
        except OSError:
            pass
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
        self.show_picture()
        self.tray.choose_picture.connect(self.choose_picture)
        self.tray.reset_picture.connect(self.reset_picture)
        self.tray.add_app.connect(self.add_app)
        self.tray.voice.connect(self.change_voice)
        self.library.changed.connect(self.apps_changed)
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
        mic = self.panel.mic_test
        mic.start.connect(self.start_mic_test)
        mic.stop.connect(self.stop_mic_test)
        mic.device_chosen.connect(self.choose_microphone)
        self.listener.level.connect(mic.set_level)
        self.listener.status.connect(self.on_voice_status)
        self.listener.partial.connect(mic.show_heard)
        self.tray.toggle_autostart.connect(autostart.set_enabled)
        self.tray.toggle_watch.connect(self.set_watch)
        self.tray.quit.connect(app.quit)

        self.watch_timer = QTimer(interval=5000, timeout=self.observe)
        self.breaks = BreakWatch(int(config["rappel_pause_minutes"]))
        self.break_timer = QTimer(interval=60_000, timeout=self.check_break)

    def start(self):
        self.robot.show()
        self.tray.show()
        self.library.refresh()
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

    def observe(self):
        self.tracker.sample()
        window = windows.current()
        if windows.program(window).lower() == "discord.exe":
            self.contacts.learn(windows.title(window))  # retient la conversation ouverte

    # --- Discord
    def show_step(self, text: str):
        self.robot.say(text)
        self.robot.act("message")

    def discord_done(self, message: str, ok: bool):
        self.robot.feel("content" if ok else "triste")
        self.say(message)

    @staticmethod
    def label(contact: dict) -> str:
        if contact["kind"] == "salon":
            where = f" (serveur {contact['server']})" if contact["server"] else ""
            return f"le salon {contact['name']}{where}"
        return ("le serveur " if contact["kind"] == "serveur" else "") + contact["name"]

    def pick(self, target: str, writing: bool = False):
        """L'ami, le serveur ou le salon désigné ; None après avoir expliqué pourquoi."""
        kind, name, server = parse_target(target)
        if kind:
            found = self.contacts.matches(name, kind, server)
        elif writing:  # « à Paul » : un ami d'abord, jamais un salon à sa place
            found = self.contacts.matches(name, "ami") or self.contacts.matches(name, "salon")
        else:
            found = self.contacts.matches(name)
        if writing and (kind == "serveur" or (not found and self.contacts.matches(name, "serveur"))):
            server_name = (self.contacts.matches(name, "serveur") or [{"name": name}])[0]["name"]
            rooms = ", ".join(c["name"] for c in self.contacts.channels(server_name)[:6])
            self.say(f"{server_name} est un serveur : dis dans quel salon."
                     + (f" Je connais : {rooms}." if rooms else ""))
            return None
        if len(found) > 1:
            self.say("Lequel ? " + ", ".join(self.label(c) for c in found[:4])
                     + ". Redis ton ordre en précisant.")
            return None
        if found:
            entry = dict(found[0])
            if entry["kind"] == "salon":  # identifiant du serveur, pour l'ouvrir directement
                owner = self.contacts.server_of(entry["server"])
                entry["server_id"] = owner["id"] if owner else ""
            return entry
        return {"name": name.strip(), "kind": kind or "ami", "id": "", "server": server,
                "aliases": [], "uses": 0}

    def ask_send(self, contact: dict, message: str):
        known = self.contacts.matches(contact["name"], contact["kind"], contact["server"])
        who = self.label(contact) + ("" if known else " (pas dans ton carnet)")
        public = "\nVisible par les membres du salon." if contact["kind"] == "salon" else ""
        self.ask(f"Envoyer à {who} ?" if contact["kind"] == "ami" else f"Envoyer dans {who} ?",
                 message + public, lambda: self.send_now(contact, message))
        self.say(f"J'envoie {'à ' if contact['kind'] == 'ami' else 'dans '}{who} ? Dis oui ou non.")

    def send_now(self, contact: dict, message: str):
        """Appelé seulement après un « oui » ou le bouton Envoyer."""
        if self.asleep or contact["kind"] == "serveur":
            return
        for entry in self.contacts.matches(contact["name"], contact["kind"], contact["server"])[:1]:
            self.contacts.used(entry)
        self.panel.hide()
        self.robot.act("message")
        self.discord.send(contact, message)

    # --- confirmations
    def ask(self, title: str, body: str, action):
        self.confirm.ask(title, body, action, self.robot)
        self.expect(30)

    def confirm_closed(self, accepted: bool):
        self.awake_until = 0.0
        self.rest()
        if not accepted:
            self.robot.say("Annulé.")

    def set_watch(self, enabled: bool):
        self.tray.set_watch_checked(enabled)
        self.watch_timer.start() if enabled else self.watch_timer.stop()

    def say(self, text: str):
        if self.asleep:
            self.missed.append(text)
            return
        self.robot.say(text)
        self.keep_confirm_on_top()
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
            if (time.monotonic() >= self.search_until and not self.cleanup.isVisible()
                    and not self.confirm.isVisible()):
                self.understand(text)
            else:
                self.execute(text)

    # --- compréhension
    def understand(self, text: str):
        self.order_number += 1
        lesson = teaching(text)
        if lesson:
            self.learn_phrase(*lesson)
            return
        learned = self.memory.recall(text)
        if not learned:
            answers = chat(text)
            if answers:
                self.robot.feel("content")
                self.say(random.choice(answers))
                return
        text = text if learned else polish(text)
        parts = split(text, self.memory)
        for part in parts:
            if len(parts) == 1 and part != text:
                self.run_guess(part, learned=bool(learned))
            else:
                self.execute(part)

    def run_guess(self, order: str, learned: bool = False, said: str = ""):
        """Exécute un ordre deviné ; ce qui est délicat est d'abord confirmé."""
        self.panel.add_line(self.config["nom"], f"(compris : {order})")

        def go():
            if said:
                self.memory.learn(said, order)  # tu as dit oui : retenu
            self.execute(order)

        if not learned and parse(order).action in ASK_FIRST:
            self.ask("Tu voulais dire ça ?", order, go)
            self.say(f"Tu veux dire « {order} » ?")
        else:
            self.execute(order)

    def learn_phrase(self, said: str, order: str):
        order = resolve(order)
        if parse(order).action == "inconnu" or teaching(order):
            self.say(f"Je ne sais pas faire « {order} ». Donne-moi un ordre de l'aide.")
            return
        self.memory.learn(said, order)
        self.robot.feel("content")
        self.say(f"Compris : « {said} » voudra dire « {order} ».")

    def ai_answer(self, number: int, said: str, order: str):
        if number != self.order_number or self.asleep:
            return
        self.rest()
        if not order or parse(order).action == "inconnu" or teaching(order):
            self.not_understood(said)
            return
        # l'IA peut se tromper : tout ce qui n'est pas anodin est confirmé
        if parse(order).action in SAFE:
            self.run_guess(order)
        else:
            self.ask("Tu voulais dire ça ?", order,
                     lambda: (self.memory.learn(said, order), self.execute(order)))
            self.say(f"Tu veux dire « {order} » ?")

    def not_understood(self, text: str):
        self.robot.feel("triste")
        entry = suggest(text)
        hint = f" Essaie : « {entry.usage} »." if entry else ""
        self.say(f"Je n'ai pas compris.{hint} Tu peux m'apprendre : « quand je dis …, fais … ».")

    def is_for_me(self, text: str) -> bool:
        """Décide si la seconde écoute vaut la peine (appelé par le fil audio)."""
        said = clean(text)
        if self.listener.testing:
            return True  # le test montre aussi l'écoute précise
        addressed = time.monotonic() < self.awake_until or find_wake(said, self.calls) is not None
        return addressed and not self.learning and not STOP.search(said) and not SLEEP.search(said)

    def open_panel(self):
        self.panel.open_near(self.robot)
        self.keep_confirm_on_top()

    def keep_confirm_on_top(self):
        """La question « oui / non » ne doit jamais être cachée."""
        if self.confirm.isVisible():
            self.confirm.raise_()

    def on_click(self):
        self.wake_up() if self.asleep else self.open_panel()

    # --- test du micro
    def start_mic_test(self):
        self.list_microphones()
        self.panel.mic_test.begin()
        self.listener.testing = True
        if not self.listener.isRunning():
            self.listener.start()

    def stop_mic_test(self):
        self.listener.testing = False
        self.panel.mic_test.end()
        if not self.config["ecoute"] and self.listener.isRunning():
            self.listener.requestInterruption()  # micro fermé comme avant le test

    def list_microphones(self):
        try:
            import sounddevice
            names = microphones(sounddevice)
        except Exception:  # pas de micro ou bibliothèque absente
            names = []
        self.panel.mic_test.set_devices(names, self.listener.device)

    def choose_microphone(self, name: str):
        self.listener.device = name
        self.mic_file.write_text(name, encoding="utf-8")
        testing = self.listener.testing
        if self.listener.isRunning():
            self.listener.requestInterruption()
            self.listener.wait(4000)
        if testing:
            self.start_mic_test()
        elif self.config["ecoute"]:
            self.listener.start()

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
        if self.listener.testing:  # pendant un test, rien n'est exécuté
            self.panel.mic_test.show_heard(precise or text, final=True,
                                           woke=find_wake(said, self.calls) is not None)
            return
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
        self.editor.cancel()
        self.pending_app = None
        self.confirm.answer(False)
        self.discord.cancel()
        self.cleanup.cancel()
        if not self.asleep:
            self.robot.say(random.choice(("D'accord.", "Ça marche.", "OK.")))
            self.rest()

    def sleep(self):
        if self.asleep:
            return
        self.editor.cancel()
        self.pending_app = None
        self.confirm.answer(False)
        self.discord.cancel()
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

    def on_voice_status(self, message: str):
        self.panel.mic_test.notice(message)
        self.say(message)

    def on_voice_error(self, message: str):
        self.listener.testing = False
        self.panel.mic_test.end("❌ " + message)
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
            apps.start(self.apps[name])
        except (OSError, AttributeError, KeyError):
            self.say(f"Impossible de lancer {name}.")
            return
        self.library.used(name)
        self.say(random.choice((f"Je lance {name}.", f"C'est parti pour {name}.", f"{name}, ça arrive.")))

    def open_app(self, spoken: str, retry: bool = True):
        name = apps.canonical(spoken, self.config["alias"])
        site = "." in name and " " not in name
        found = None if site else self.library.find(apps.FULL_NAMES.get(name, name))
        if found:
            self.launch(found)
        elif (retry and not site and name not in actions.APPS
              and (self.library.scanning or time.monotonic() - self.library.scanned_at > 60)):
            self.pending_app = spoken  # peut-être installée depuis la dernière analyse
            self.robot.say("Je cherche dans tes applications…")
            self.library.refresh()
        else:
            self.say(actions.open_target(name))

    def apps_changed(self):
        self.apps = self.library.apps
        self.panel.set_apps(self.apps)
        if self.transcriber:
            self.transcriber.set_words(self.contact_names + self.library.favorites())
        pending, self.pending_app = self.pending_app, None
        if pending and not self.asleep:
            self.open_app(pending, retry=False)

    def add_app(self):
        path, _ = QFileDialog.getOpenFileName(None, "Quelle application ?", "",
                                              "Applications (*.exe *.lnk *.url *.bat)")
        if path:
            self.say(f"J'ai ajouté {self.library.add(path)}.")

    # --- apparence et voix
    def show_picture(self):
        picture = avatar.load(PICTURE)
        self.robot.set_picture(picture)
        self.tray.set_picture(picture)

    def choose_picture(self):
        path, _ = QFileDialog.getOpenFileName(None, "Choisis son apparence", "",
                                              "Images (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        if avatar.prepare(path, PICTURE):
            self.show_picture()
            self.say("Voilà mon nouveau visage.")
        else:
            self.say("Je n'arrive pas à lire cette image.")

    def reset_picture(self):
        PICTURE.unlink(missing_ok=True)
        self.show_picture()

    def change_voice(self, mode: str):
        self.speaker.set_mode(mode)
        try:
            self.settings_file.write_text(json.dumps({"voix_moteur": mode}), encoding="utf-8")
        except OSError as error:
            print(f"Réglage non gardé : {error}")
        if mode == "naturelle":
            self.say("Voix naturelle. Ce que je dis à voix haute est envoyé à Microsoft.")
        else:
            self.say(self.speaker.description())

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

    def window_order(self, cmd):
        if cmd.action == "taper":
            window = windows.current()
            # le panneau a le clavier : on ne sait pas où écrire
            if not window or windows.program(window).lower().startswith("python"):
                self.say("Clique d'abord là où écrire, puis demande-le-moi à la voix.")
                return
            clipboard = QGuiApplication.clipboard()
            before = clipboard.text()
            clipboard.setText(cmd.arg)
            windows.press("ctrl", "v")
            QTimer.singleShot(500, lambda: clipboard.setText(before))
            self.robot.say("C'est écrit.")
            return
        name, _, side = cmd.arg.partition("|")
        name = name or side  # « agrandis <appli> »
        window = windows.find(apps.canonical(name, self.config["alias"]))
        if not window:
            self.robot.feel("triste")
            self.say(f"Je ne vois pas de fenêtre « {name} ».")
        elif cmd.action == "placer":
            windows.place(window, side)
        elif cmd.action == "agrandir":
            windows.place(window, "plein")
        elif cmd.action == "reduire":
            windows.minimize(window)
        else:
            self.ask("Fermer cette fenêtre ?", windows.title(window), lambda: windows.close(window))
            self.say("Je la ferme ? Dis oui ou non.")

    def power_order(self, cmd):
        if cmd.action == "veille_pc":
            title, action = "Mettre le PC en veille ?", power.sleep
        else:
            restart = cmd.action == "redemarrer"
            minutes = int(cmd.arg or 1)
            title = f"{'Redémarrer' if restart else 'Éteindre'} le PC dans {minutes} min ?"

            def action():
                done = power.shutdown(minutes, restart)
                self.say("C'est programmé. « Annule l'extinction » pour arrêter." if done
                         else "Je n'ai pas pu programmer l'arrêt.")

        self.ask(title, "Enregistre ton travail avant.", action)
        self.say(title + " Dis oui ou non.")

    def ring(self):
        for message in self.reminders.pop_due():
            self.wake_up()
            self.app.beep()
            self.robot.act("rappel")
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
        if self.confirm.isVisible():
            answer = clean(strip_punctuation(text))
            if answer in ("oui", "confirme", "vas y", "envoie", "ok"):
                self.confirm.answer(True)
                return
            self.confirm.answer(False)  # tout autre chose annule
            if answer in ("non", "annule", "stop"):
                return
        cmd = parse(text)
        if cmd.action in EFFECTS:
            self.robot.act(EFFECTS[cmd.action])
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
            where = files.folder(cmd.arg)
            if where:
                try:
                    os.startfile(where)
                    self.say(f"J'ouvre {where.name}.")
                except (OSError, AttributeError):
                    self.say("Impossible d'ouvrir ce dossier.")
                return
            self.open_app(cmd.arg)
        elif cmd.action in EDITOR_ORDERS:
            self.editor.run(cmd)
        elif cmd.action == "actualiser_applis":
            self.library.refresh()
            self.say("Je relis la liste de tes applications.")
        elif cmd.action == "voix":
            self.change_voice(cmd.arg.split()[-1].lower())
        elif cmd.action == "quelle_voix":
            self.say(self.speaker.description())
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
        elif cmd.action == "oublier":
            self.ask("Oublier tes phrases ?", f"{len(self.memory.items)} phrase(s) apprise(s).",
                     self.memory.clear)
            self.say("J'oublie tout ce que tu m'as appris ? Dis oui ou non.")
        elif cmd.action == "test_micro":
            self.open_panel()
            self.panel.show_mic_test()
            self.start_mic_test()
        elif cmd.action == "discord_micro":
            self.discord.toggle_mic()
        elif cmd.action == "discord_casque":
            self.discord.toggle_deafen()
        elif cmd.action == "discord_aller":
            contact = self.pick(cmd.arg)
            if contact:
                self.discord.go_to(contact)
        elif cmd.action == "discord_message":
            name, message = cmd.arg.split("|", 1)
            contact = self.pick(name, writing=True)
            if contact:
                self.ask_send(contact, message[:1].upper() + message[1:])
        elif cmd.action == "composer":
            self.open_panel()
            found = self.contacts.matches(cmd.arg, "ami")
            self.panel.show_contacts(found[0]["name"] if len(found) == 1 else cmd.arg)
        elif cmd.action in ("contacts", "amis", "serveurs"):
            self.open_panel()
            self.panel.show_contacts(servers=cmd.action == "serveurs")
            self.say(f"Je connais {len(self.contacts.of('ami'))} amis, "
                     f"{len(self.contacts.of('serveur'))} serveurs et "
                     f"{len(self.contacts.of('salon'))} salons.")
        elif cmd.action == "salons":
            found = self.contacts.matches(cmd.arg, "serveur")
            if len(found) != 1:
                self.say("Je ne trouve pas ce serveur, ou il y en a plusieurs.")
            else:
                rooms = ", ".join(c["name"] for c in self.contacts.channels(found[0]["name"]))
                self.say(f"Salons de {found[0]['name']} : {rooms or 'aucun connu'}.")
        elif cmd.action == "ajouter_contact":
            name = cmd.arg.strip("|")
            if self.contacts.add(name.lstrip("@"), "ami"):
                self.say(f"{name} est dans tes amis.")
        elif cmd.action == "ajouter_type":
            what, rest = cmd.arg.split("|", 1)
            kind = {"le serveur": "serveur", "le salon": "salon"}.get(what.lower(), "ami")
            server = ""
            if kind == "salon":
                _, rest, server = parse_target("le salon " + rest)
                if not server:
                    self.say("Dans quel serveur ? Dis « ajoute le salon général du serveur … ».")
                    return
            if self.contacts.add(rest, kind, server=server):
                self.say(f"J'ai ajouté {what.split()[-1]} {rest}.")
        elif cmd.action == "surnom":
            name, nickname = cmd.arg.split("|", 1)
            kind, name, _ = parse_target(name)
            self.say(f"D'accord, {nickname} c'est {name}." if self.contacts.nickname(name, nickname, kind)
                     else "Je ne trouve pas ce nom, ou il y en a plusieurs.")
        elif cmd.action in ("placer", "agrandir", "reduire", "fermer", "taper"):
            self.window_order(cmd)
        elif cmd.action in ("eteindre", "redemarrer", "veille_pc"):
            self.power_order(cmd)
        elif cmd.action == "annuler_arret":
            self.say("Extinction annulée." if power.cancel() else "Aucune extinction prévue.")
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
        elif self.config["ia"]:
            self.robot.set_state("pense")
            self.assistant.ask(self.order_number, cmd.arg)
        else:
            self.not_understood(cmd.arg)
