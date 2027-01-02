"""Discord simulé : rapidité, sécurité et presse-papiers."""
import os
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from services import discord, windows
from services.voice import volume

PAUL = {"name": "Paul", "kind": "ami", "id": "", "server": "", "aliases": [], "uses": 0}


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


class FakeDiscord(unittest.TestCase):
    def setUp(self):
        QApplication.instance() or QApplication([])
        self.saved = {n: getattr(windows, n) for n in
                      ("find", "current", "focus", "is_front", "press", "title")}
        self.keys, self.title = [], "Discord"
        windows.find = lambda name: 1
        windows.current = lambda: 1
        windows.focus = lambda w: True
        windows.is_front = lambda p: True
        windows.title = lambda w: self.title
        windows.press = self.press
        QGuiApplication.clipboard().setText("mon texte")

    def tearDown(self):
        for name, value in self.saved.items():
            setattr(windows, name, value)

    def press(self, *keys):
        self.keys.append("+".join(keys))
        if keys == ("enter",) and self.keys.count("enter") == 1:
            QTimer.singleShot(200, lambda: setattr(self, "title", self.arrive))

    def run_send(self, arrive):
        self.arrive, results = arrive, []
        bot = discord.Discord()
        bot.done.connect(lambda message, ok: results.append((ok, time.monotonic())))
        start = time.monotonic()
        bot.send(PAUL, "salut")
        while not results and time.monotonic() - start < 10:
            wait(50)
        wait(600)
        return results[0][0], results[0][1] - start

    def test_fast_and_clipboard_restored(self):
        ok, seconds = self.run_send("Discord | @Paul")
        self.assertTrue(ok)
        self.assertEqual(self.keys.count("enter"), 2)
        self.assertLess(seconds, 3)
        self.assertEqual(QGuiApplication.clipboard().text(), "mon texte")

    def test_wrong_conversation_is_not_sent(self):
        ok, _ = self.run_send("Discord | @Marie")
        self.assertFalse(ok)
        self.assertEqual(self.keys.count("enter"), 1)  # seulement la recherche
        self.assertEqual(QGuiApplication.clipboard().text(), "mon texte")

    def test_already_there(self):
        self.title = "Discord | @Paul"
        ok, _ = self.run_send("Discord | @Paul")
        self.assertTrue(ok)
        self.assertNotIn("ctrl+k", self.keys)

    def test_volume(self):
        self.assertEqual(volume(bytes(200)), 0)
        self.assertGreater(volume((8000).to_bytes(2, "little") * 100), 60)


if __name__ == "__main__":
    unittest.main()
