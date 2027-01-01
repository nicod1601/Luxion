import unittest

from core.commands import parse
from core.speech import speakable, strip_punctuation
from core.understand import polish, split


class Voice(unittest.TestCase):
    def test_discord(self):
        cases = {
            "coupe mon micro": "discord_micro", "remets le micro": "discord_micro",
            "coupe le casque": "discord_casque", "coupe le son": "muet",
            "va sur général sur discord": "discord_aller", "discord va sur paul": "discord_aller",
            "envoie un message à paul que j'arrive": "discord_message",
            "écris à paul sur discord : à tout de suite": "discord_message",
            "ouvre discord": "ouvrir", "va à gauche": "aller",
            "passe sur chrome": "afficher", "réduis tout": "bureau",
            "répète": "repeter", "parle plus vite": "plus_vite", "parle": "parler",
        }
        for text, action in cases.items():
            with self.subTest(text):
                self.assertEqual(parse(text).action, action)
        self.assertEqual(parse("envoie à paul que je suis là et que ça va").arg,
                         "paul|je suis là et que ça va")

    def test_understanding(self):
        self.assertEqual(polish("euh alors monte le son s'il te plaît"), "monte le son")
        self.assertEqual(polish("monte le sont"), "monte le son")
        self.assertEqual(split("ouvre discord et monte le son"), ["ouvre discord", "monte le son"])
        self.assertEqual(split("note acheter du pain et du lait"),
                         ["note acheter du pain et du lait"])
        self.assertEqual(len(split("monte le son puis efface test dans bureau")), 1)

    def test_text(self):
        self.assertEqual(strip_punctuation("OK Luxion, lance Chrome."), "OK Luxion lance Chrome")
        self.assertEqual(strip_punctuation("combien font 2,5 plus 1 ?"), "combien font 2,5 plus 1")
        self.assertNotIn("http", speakable("Voir https://a.fr ● ici"))
        self.assertLess(len(speakable("Une phrase. " * 100)), 330)


if __name__ == "__main__":
    unittest.main()
