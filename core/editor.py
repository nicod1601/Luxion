"""Ordres VS Code : ce que le contrôleur fait de « formate le code », « commit … »."""
import re

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

from core.speech import words_to_digits
from services import actions, vscode, windows

SECRET = re.compile(r"(^|/)\.env|\.pem$|\.key$|id_rsa|secret|password|mot.?de.?passe|token", re.I)
# ordre -> (raccourci de vscode.KEYS, ce que Luxion répond)
SHORTCUTS = {
    "vs_enregistrer": ("enregistrer", "Tout est enregistré."),
    "vs_formater": ("formater", "Je remets le code au propre."),
    "vs_terminal": ("terminal", "Et voilà pour le terminal."),
    "vs_executer": ("executer", "Je lance le débogage."),
    "vs_commenter": ("commenter", "C'est commenté."),
    "vs_decommenter": ("decommenter", "C'est décommenté."),
    "vs_nouveau": ("nouveau", "Nouveau fichier."),
    "vs_fermer_onglet": ("fermer_onglet", "Onglet fermé."),
}
# ordre -> zone de saisie de vscode.PROMPTS
PROMPTS = {"vs_chercher": "chercher", "vs_fichier": "fichier", "vs_ligne": "ligne"}


class Editor:
    """Parle et confirme à travers le contrôleur ; tape seulement dans VS Code."""

    def __init__(self, controller):
        self.app = controller
        self.last_project = None
        self.task = 0  # change à chaque nouvel ordre ou « stop »

    def cancel(self):
        self.task += 1

    def run(self, cmd):
        if cmd.action in SHORTCUTS:
            name, reply = SHORTCUTS[cmd.action]
            steps = [lambda chord=chord: windows.press(*chord) for chord in vscode.KEYS[name]]
            self.type_in_editor(steps, reply)
        elif cmd.action in PROMPTS:
            self.prompt(PROMPTS[cmd.action], cmd.arg.strip())
        elif cmd.action == "vs_projets":
            self.list_projects()
        elif cmd.action == "vs_ouvrir":
            self.open(cmd.arg)
        elif cmd.action == "vs_git":
            self.with_project(lambda folder: self.app.say(vscode.status(folder)))
        elif cmd.action == "vs_commit":
            self.with_project(lambda folder: self.ask_commit(folder, cmd.arg.strip()))
        elif cmd.action == "vs_expliquer":
            self.with_selection(self.explain)
        elif cmd.action == "vs_erreur":
            self.with_selection(self.search_error)

    # --- projets
    def list_projects(self):
        known = vscode.projects()
        if not known:
            self.app.say("Je ne trouve aucun projet ouvert dans VS Code.")
            return
        self.app.open_panel()
        self.app.say("Tes projets récents : " + ", ".join(vscode.name_of(p) for p in known[:10]) + ".")

    def open(self, name: str):
        path = vscode.find_project(name, vscode.projects())
        if not path:
            self.app.robot.feel("triste")
            self.app.say(f"Je ne connais pas le projet « {name} ». Dis « mes projets ».")
        elif vscode.open_project(path):
            self.last_project = path
            self.app.say(f"J'ouvre le projet {vscode.name_of(path)}.")
        else:
            self.app.say("Je ne trouve pas VS Code sur ce PC.")

    def with_project(self, action):
        """Le projet affiché par VS Code, sinon le dernier utilisé."""
        known = vscode.projects()
        window = windows.find_program(*vscode.PROGRAMS)
        folder = (vscode.current_project(windows.title(window), known) if window else None)
        folder = folder or self.last_project or next(iter(known), None)
        if folder and folder.is_dir():
            action(folder)
        else:
            self.app.say("Ouvre d'abord un projet dans VS Code.")

    def ask_commit(self, folder, message: str):
        result = vscode.changes(folder)
        if result is None or not result[1]:
            self.app.say(vscode.status(folder))
            return
        branch, files = result
        body = f"Message : {message}\n\n" + "\n".join(files[:10])
        if len(files) > 10:
            body += f"\n… et {len(files) - 10} autres"
        risky = [f for f in files if SECRET.search(f)]
        if risky:
            body += "\n\n⚠ Ressemble à un secret : " + ", ".join(risky[:3])
        name = vscode.name_of(folder)
        self.app.ask(f"Commit dans {name} ({branch}) ?", body,
                     lambda: self.app.say(vscode.commit(folder, message)))
        self.app.say(f"J'enregistre {len(files)} fichier(s) de {name} dans git ? Dis oui ou non.")

    # --- taper dans VS Code
    def type_in_editor(self, steps, reply: str = "", delay: int = 250):
        """Affiche VS Code puis joue les étapes, tant qu'il reste la fenêtre active."""
        window = windows.find_program(*vscode.PROGRAMS)
        if not window:
            self.app.robot.feel("triste")
            self.app.say("VS Code n'est pas ouvert.")
            return
        program = windows.program(window)
        self.app.panel.hide()
        self.app.bar.hide()
        # Alt ouvrirait le menu de VS Code : on ne change de fenêtre que s'il le faut
        if not windows.is_front(program) and not windows.focus(window):
            self.app.say("Je n'arrive pas à afficher VS Code.")
            return
        self.cancel()
        task, todo = self.task, list(steps)

        def next_step():
            if task != self.task:
                return
            if not windows.is_front(program):
                self.app.say("J'arrête : VS Code n'est plus la fenêtre active.")
                return
            todo.pop(0)()
            if todo:
                QTimer.singleShot(delay, next_step)
            elif reply:
                self.app.say(reply)

        QTimer.singleShot(delay, next_step)

    @staticmethod
    def paste(text: str):
        clipboard = QGuiApplication.clipboard()
        before = clipboard.text()
        clipboard.setText(text)
        windows.press("ctrl", "v")
        QTimer.singleShot(200, lambda: clipboard.setText(before))

    def prompt(self, kind: str, text: str):
        if kind == "ligne":
            text = words_to_digits(text)
            if not text.isdigit():
                self.app.say("Dis le numéro, par exemple : va à la ligne 42.")
                return
        opener = vscode.PROMPTS[kind]
        self.type_in_editor([lambda: windows.press(*opener), lambda: self.paste(text),
                             lambda: windows.press("enter")], delay=350)

    # --- code sélectionné
    def with_selection(self, action):
        """La sélection de VS Code, sinon ce que tu as copié toi-même (terminal).

        Ctrl+Inser et non Ctrl+C : dans un terminal, Ctrl+C arrêterait ton programme.
        """
        clipboard = QGuiApplication.clipboard()
        before = clipboard.text()

        def use(text):
            if text.strip():
                action(text.strip())
            else:
                self.app.say("Sélectionne d'abord le code ou l'erreur, puis redemande.")

        def read():
            selected = clipboard.text()
            if before and selected != before:
                clipboard.setText(before)
            use(selected)

        if not windows.find_program(*vscode.PROGRAMS):
            use(before)
            return
        self.type_in_editor([lambda: windows.press("ctrl", "insert"), read], delay=350)

    def explain(self, code: str):
        first = code.splitlines()[0][:60]
        self.app.robot.say(f"Je regarde : « {first} »…")
        self.app.robot.set_state("pense")
        self.app.assistant.explain(code)

    def explained(self, text: str):
        self.app.rest()
        if not text:
            self.app.say("Pour expliquer du code, il me faut l'IA locale : installe Ollama, "
                         "en relançant installer.bat.")
            return
        self.app.open_panel()
        self.app.say(text)

    def search_error(self, text: str):
        query = next(line.strip() for line in reversed(text.splitlines()) if line.strip())[:200]
        self.app.ask("Envoyer ça à Google ?", query,
                     lambda: self.app.say(actions.search(query)))
        self.app.say("Je cherche ça sur Google ? Dis oui ou non.")
