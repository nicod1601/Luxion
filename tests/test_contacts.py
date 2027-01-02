import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from core.commands import parse
from services.contacts import Contacts, parse_title


class ContactsTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.book = Contacts(self.folder / "c.json")

    def test_title(self):
        self.assertEqual(parse_title("(3) Discord | @Paul"), ("ami", "Paul"))
        self.assertEqual(parse_title("#général | Mon serveur - Discord"), ("salon", "général"))
        self.assertIsNone(parse_title("Discord"))

    def test_import_match_nickname(self):
        path = self.folder / "package.zip"
        index = {"111111111111111111": "Direct Message with paulo_93#0",
                 "222222222222222222": "général in Serveur", "3": None}
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("Messages/index.json", json.dumps(index))
        self.assertEqual(self.book.import_package(str(path)), 2)
        self.assertEqual(self.book.import_package(str(path)), 0)
        self.assertEqual(self.book.matches("paulo")[0]["id"], "111111111111111111")
        self.assertTrue(self.book.nickname("paulo_93", "Paul"))
        self.assertEqual(self.book.matches("paul")[0]["name"], "paulo_93")
        self.assertEqual(self.book.matches("zzzz"), [])

    def test_ambiguous(self):
        self.book.add("Paul Martin")
        self.book.add("Paul Durand")
        self.assertEqual(len(self.book.matches("paul")), 2)

    def test_commands(self):
        cases = {
            "envoie à paul que j'arrive": "discord_message", "message à paul": "composer",
            "envoie un message à paul": "composer", "écris à paul que salut": "discord_message",
            "écris bonjour": "taper", "mes contacts": "contacts",
            "ajoute paul à mes contacts": "ajouter_contact", "surnom de paulo est paul": "surnom",
            "mets chrome à gauche": "placer", "range chrome à droite": "placer",
            "range téléchargements": "ranger", "va à gauche": "aller", "mets en pause": "lecture",
            "agrandis code": "agrandir", "réduis discord": "reduire", "réduis tout": "bureau",
            "ferme brave": "fermer", "ferme-toi": "dormir", "éteins-toi": "dormir",
            "éteins le pc dans 30 min": "eteindre", "redémarre le pc": "redemarrer",
            "annule l'extinction": "annuler_arret", "annule les rappels": "sans_rappel",
            "mets à jour": "installer",
        }
        for text, action in cases.items():
            with self.subTest(text):
                self.assertEqual(parse(text).action, action)


if __name__ == "__main__":
    unittest.main()
