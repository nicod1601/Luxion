import json
import os
import subprocess
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from core.commands import parse
from core.understand import SAFE, resolve
from services import ai, apps, clips, vscode


class Orders(unittest.TestCase):
    def test_editor_orders(self):
        cases = {
            "mes projets": "vs_projets", "ouvre le projet luxion": "vs_ouvrir",
            "enregistre tout": "vs_enregistrer", "formate le code": "vs_formater",
            "affiche le terminal": "vs_terminal", "exécute le code": "vs_executer",
            "commente la sélection": "vs_commenter", "décommente": "vs_decommenter",
            "cherche dans le projet paintEvent": "vs_chercher", "va à la ligne 42": "vs_ligne",
            "va au fichier robot.py": "vs_fichier", "état git": "vs_git",
            "commit corrige la voix": "vs_commit", "explique ce code": "vs_expliquer",
            "explique-moi cette erreur": "vs_expliquer", "cherche cette erreur": "vs_erreur",
            "actualise mes applications": "actualiser_applis", "voix naturelle": "voix",
            "passe à la voix locale": "voix", "mets la voix de windows": "voix",
            "quelle est ta voix ?": "quelle_voix",
        }
        for text, action in cases.items():
            with self.subTest(text):
                self.assertEqual(parse(text).action, action)
        self.assertEqual(parse("ouvre le projet mon site dans vs code").arg, "mon site")
        self.assertEqual(parse("cherche dans le projet paintEvent").arg, "paintEvent")
        self.assertEqual(resolve("tu peux formater le code"), "formate le code")

    def test_old_orders_unchanged(self):
        cases = {"lance code": "ouvrir", "ouvre le terminal": "ouvrir", "passe sur chrome": "afficher",
                 "cherche les volcans": "chercher", "ferme chrome": "fermer", "va à gauche": "aller"}
        for text, action in cases.items():
            with self.subTest(text):
                self.assertEqual(parse(text).action, action)

    def test_nothing_risky_without_agreement(self):
        self.assertFalse({"vs_commit", "vs_executer", "vs_erreur", "vs_fermer_onglet"} & SAFE)


class Applications(unittest.TestCase):
    APPS = dict.fromkeys(["Microsoft Word", "Visual Studio Code", "OBS Studio", "Steam",
                          "Epic Games Launcher", "Counter-Strike 2", "Grand Theft Auto",
                          "Paramètres", "Discord", "Calculatrice"], "x")

    def test_find(self):
        cases = {"word": "Microsoft Word", "obs": "OBS Studio", "steam": "Steam",
                 "visual studio code": "Visual Studio Code", "parametre": "Paramètres",
                 "counter strike": "Counter-Strike 2", "gta": "Grand Theft Auto",
                 "discorde": "Discord", "epic games": "Epic Games Launcher"}
        for said, expected in cases.items():
            with self.subTest(said):
                self.assertEqual(apps.find(said, self.APPS), expected)
        for said in ("photoshop", "ab", ""):
            self.assertIsNone(apps.find(said, self.APPS))

    def test_habits_break_ties(self):
        names = {"Brave Beta": "x", "Brave Dev1": "x"}
        self.assertEqual(apps.find("brave", names, {"Brave Dev1": 3}), "Brave Dev1")

    def test_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            menu = root / "Microsoft/Windows/Start Menu/Programs/Outils"
            menu.mkdir(parents=True)
            (menu / "Bloc.lnk").write_text("")
            (menu / "Uninstall Bloc.lnk").write_text("")
            steam = root / "Steam/steamapps"
            steam.mkdir(parents=True)
            (steam / "appmanifest_730.acf").write_text('"appid" "730"\n"name" "Counter-Strike 2"')
            epic = root / "Epic/EpicGamesLauncher/Data/Manifests"
            epic.mkdir(parents=True)
            (epic / "a.item").write_text(json.dumps({"DisplayName": "Fortnite", "AppName": "Fn"}))
            env = {"PROGRAMDATA": str(root)}
            self.assertEqual({n for n, _ in apps.start_menu(env)}, {"Bloc", "Uninstall Bloc"})
            self.assertEqual(list(apps.steam_games(root / "Steam")),
                             [("Counter-Strike 2", "steam://rungameid/730")])
            self.assertEqual([n for n, _ in apps.epic_games(env)], ["Fortnite"])
            with mock.patch.dict(os.environ, env, clear=True):
                found = apps.scan()
            self.assertEqual(set(found), {"Bloc", "Fortnite"})  # pas la désinstallation

    def test_store(self):
        output = json.dumps([{"Name": "Photos", "AppID": "Microsoft.Photos_x!App"},
                             {"Name": "Aide en ligne", "AppID": "http://exemple.fr"}])
        self.assertEqual(apps.parse_store(output),
                         [("Photos", "shell:AppsFolder\\Microsoft.Photos_x!App")])
        self.assertEqual(apps.parse_store("erreur"), [])


class Code(unittest.TestCase):
    def test_projects(self):
        self.assertEqual(vscode.uri_to_path("file:///c%3A/Dev/Mon%20site"), Path("c:/Dev/Mon site"))
        self.assertIsNone(vscode.uri_to_path("vscode-remote://ssh/home/a"))
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp, "Luxion")
            project.mkdir()
            store = Path(tmp, "storage/abc")
            store.mkdir(parents=True)
            (store / "workspace.json").write_text(json.dumps({"folder": project.as_uri()}))
            known = vscode.projects([store.parent])
            self.assertEqual(known, [project])
            self.assertEqual(vscode.find_project("luxion", known), project)
            title = "main.py - Luxion - Visual Studio Code"
            self.assertEqual(vscode.current_project(title, known), project)

    def test_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertIn("pas un dépôt", vscode.status(folder))
            env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
            subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
            (folder / "a b.txt").write_text("x")
            with mock.patch.dict(os.environ, env):
                self.assertEqual(vscode.changes(folder)[1], ["a b.txt"])
                self.assertIn("enregistré", vscode.commit(folder, 'un "message" & rien'))
                self.assertIn("rien à enregistrer", vscode.status(folder))


class Voice(unittest.TestCase):
    def test_recordings(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "je-t-ecoute.wav").write_text("")
            (folder / "ok-2.mp3").write_text("")
            self.assertEqual(clips.find("Je t'écoute.", folder).name, "je-t-ecoute.wav")
            self.assertEqual(clips.find("OK.", folder).name, "ok-2.mp3")
            self.assertIsNone(clips.find("Je", folder))


class LocalAI(unittest.TestCase):
    def test_model_for_the_pc(self):
        from installer_ollama import choose_model
        self.assertEqual(choose_model(3.9, 0), "qwen3.5:2b")
        self.assertEqual(choose_model(7.8, 0), "qwen3.5:4b")
        self.assertEqual(choose_model(31.8, 0), "qwen3.5:4b")  # sans carte, le 9b traîne
        self.assertEqual(choose_model(31.8, 12), "qwen3.5:9b")

    def test_best_installed_model(self):
        self.assertEqual(ai.pick_model(["llama3:8b", "qwen3.5:4b"]), "qwen3.5:4b")
        self.assertEqual(ai.pick_model(["nomic-embed-text:latest", "llama3:8b"]), "llama3:8b")

    def test_no_thinking_and_text_around_json(self):
        sent = []

        def call(path, payload=None, timeout=0):
            sent.append(payload)
            return {"message": {"content": 'Voici : {"ordre": "monte le son"}'}}

        self.assertEqual(ai.translate("plus de bruit", "qwen3.5:4b", call), "monte le son")
        self.assertIs(sent[0]["think"], False)

    def test_old_model_without_the_option(self):
        def call(path, payload=None, timeout=0):
            if "think" in payload:
                raise urllib.error.HTTPError(path, 400, "think", {}, None)
            return {"message": {"content": "C'est une boucle."}}

        self.assertEqual(ai.explain("for x in y: pass", "vieux", call), "C'est une boucle.")


class Picture(unittest.TestCase):
    def test_background_removed_but_not_the_subject(self):
        from PySide6.QtGui import QColor, QImage, QPainter
        from ui.avatar import cut_background
        image = QImage(40, 40, QImage.Format_RGB32)
        image.fill(QColor("white"))
        p = QPainter(image)
        p.fillRect(10, 10, 20, 20, QColor("black"))
        p.fillRect(15, 15, 10, 10, QColor("white"))  # un reflet à l'intérieur
        p.end()
        cut = cut_background(image)
        self.assertEqual(cut.pixelColor(0, 0).alpha(), 0)
        self.assertEqual(cut.pixelColor(12, 12).alpha(), 255)
        self.assertEqual(cut.pixelColor(20, 20).alpha(), 255)


if __name__ == "__main__":
    unittest.main()
