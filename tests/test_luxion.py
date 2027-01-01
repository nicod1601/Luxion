"""Lancer : python -m unittest"""
import unittest

from core.commands import parse
from core.speech import normalize
from services.calc import compute
from services.presence import BreakWatch
from services.weather import report


class Commands(unittest.TestCase):
    def test_actions(self):
        cases = {
            "quelle heure est-il": "heure", "quelle heure est il": "heure",
            "météo": "meteo", "quel temps fait il à Rouen": "meteo",
            "combien font 2 plus 2": "calcul", "monte le son": "plus_fort",
            "coupe le son": "muet", "mets en pause": "lecture", "musique suivante": "suivant",
            "capture d'écran": "capture", "fais une capture d ecran": "capture",
            "minuteur 5 minutes": "minuteur", "tableau de bord": "tableau",
            "bilan semaine": "bilan_semaine", "mode travail": "routine",
            "lance le mode travail": "routine",
            # les anciens ordres ne changent pas
            "mode concentration 25": "concentration", "lance chrome": "ouvrir",
            "mets à jour": "installer", "reste": "rester", "bilan": "bilan",
            "fais une recherche sur les volcans": "chercher",
            "rappelle-moi dans 10 min": "rappel",
        }
        for text, action in cases.items():
            with self.subTest(text):
                self.assertEqual(parse(text).action, action)

    def test_calc(self):
        self.assertEqual(compute("12 fois 7"), "Ça fait 84.")
        self.assertEqual(compute(normalize("vingt et un plus un")), "Ça fait 22.")
        self.assertEqual(compute("15 % de 80"), "Ça fait 12.")
        self.assertEqual(compute("10 divisé par 4"), "Ça fait 2,5.")
        self.assertIn("zéro", compute("1 / 0"))
        self.assertIn("ne sais pas", compute("__import__('os')"))
        self.assertIn("ne sais pas", compute("9**9**9"))

    def test_break(self):
        watch = BreakWatch(3)
        self.assertEqual([watch.tick(0), watch.tick(0), watch.tick(0)], [False, False, True])
        watch.tick(0)
        watch.tick(600)  # absent
        self.assertEqual(watch.worked, 0)

    def test_weather(self):
        def fake(url, **_):
            if "geocoding" in url:
                return {"results": [{"name": "Rouen", "latitude": 49.4, "longitude": 1.1}]}
            return {"current": {"temperature_2m": 7.2, "weather_code": 61},
                    "daily": {"temperature_2m_min": [3], "temperature_2m_max": [9],
                              "precipitation_probability_max": [80]}}
        self.assertIn("pluie faible", report("rouen", fake))
        self.assertIn("ne trouve pas", report("xx", lambda *a, **k: {}))


if __name__ == "__main__":
    unittest.main()
