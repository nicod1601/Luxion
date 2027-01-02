import tempfile
import unittest
from pathlib import Path

from services import speech_model as sm


def build(folder, good=True):
    for name in ("am/final.mdl", "conf/model.conf", "graph/HCLr.fst"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("x")
    if good:
        (folder / "ok").write_text("x")


class Model(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.folder, self.base = tmp / "projet" / "fr", tmp / "appdata"
        self.fetched = 0

    def fetch(self, base):
        self.fetched += 1
        target = sm._fresh(base) / sm.NAME
        build(target)
        return target

    def load(self, messages=None, folder=None):
        def factory(path):
            if not (Path(path) / "ok").exists():
                raise Exception("Failed to create a model")
            return path
        status = messages.append if messages is not None else (lambda text: None)
        return sm.load(factory, status, folder or self.folder, self.fetch, self.base)

    def test_missing_is_downloaded_once(self):
        self.load()
        self.load()
        self.assertEqual(self.fetched, 1)

    def test_broken_folder_is_left_alone(self):
        build(self.folder, good=False)
        messages = []
        path = self.load(messages)
        self.assertIn("répare", messages[0])
        self.assertTrue(path.startswith(str(self.base)))
        self.assertTrue((self.folder / "am" / "final.mdl").exists())  # rien de supprimé

    def test_nested_model_is_found_without_download(self):
        build(self.folder, good=False)
        build(self.folder / sm.NAME)
        self.assertEqual(self.load(), str(self.folder / sm.NAME))
        self.assertEqual(self.fetched, 0)

    def test_accented_path_is_copied(self):
        folder = self.folder.parent / "Téléchargé"
        build(folder)
        self.assertTrue(self.load(folder=folder).isascii())
        self.assertEqual(self.fetched, 0)


if __name__ == "__main__":
    unittest.main()
