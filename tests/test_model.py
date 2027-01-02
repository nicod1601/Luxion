import tempfile
import unittest
from pathlib import Path

from services import speech_model as sm


def build(folder):
    for name in ("am/final.mdl", "conf/model.conf", "graph/HCLr.fst"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("x")


class Model(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.fetched = []

    def fetch(self, folder):
        self.fetched.append(folder)
        build(folder)
        (folder / "ok").write_text("x")

    def factory(self, path):
        if not (Path(path) / "ok").exists():
            raise Exception("Failed to create a model")
        return path

    def test_missing_is_downloaded(self):
        sm.load(self.factory, folder=self.tmp / "fr", fetch=self.fetch)
        self.assertEqual(len(self.fetched), 1)

    def test_broken_is_repaired(self):
        build(self.tmp / "fr")
        messages = []
        sm.load(self.factory, messages.append, self.tmp / "fr", self.fetch)
        self.assertEqual(len(self.fetched), 1)
        self.assertIn("répare", messages[0])

    def test_good_model_is_not_downloaded_again(self):
        self.fetch(self.tmp / "fr")
        self.fetched.clear()
        sm.load(self.factory, folder=self.tmp / "fr", fetch=self.fetch)
        self.assertEqual(self.fetched, [])

    def test_accented_path_is_copied(self):
        folder = self.tmp / "Téléchargé" / "fr"
        self.fetch(folder)
        path = sm.load(self.factory, folder=folder, fetch=self.fetch)
        self.assertTrue(path.isascii())


if __name__ == "__main__":
    unittest.main()
