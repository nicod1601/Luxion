"""Météo avec Open-Meteo (sans clé). Seul le nom de la ville est envoyé."""
import json
import threading
import urllib.request
from urllib.parse import urlencode

from PySide6.QtCore import QObject, Signal

SKY = {0: "ciel dégagé", 1: "plutôt dégagé", 2: "partiellement nuageux", 3: "couvert",
       45: "brouillard", 48: "brouillard givrant", 51: "bruine légère", 53: "bruine",
       55: "forte bruine", 61: "pluie faible", 63: "pluie", 65: "forte pluie",
       71: "neige faible", 73: "neige", 75: "forte neige", 80: "averses",
       81: "averses", 82: "fortes averses", 95: "orage", 96: "orage avec grêle",
       99: "orage avec grêle"}


def _get(url: str, **params) -> dict:
    with urllib.request.urlopen(f"{url}?{urlencode(params)}", timeout=10) as answer:
        return json.load(answer)


def report(city: str, get=_get) -> str:
    try:
        places = get("https://geocoding-api.open-meteo.com/v1/search",
                     name=city, count=1, language="fr").get("results")
        if not places:
            return f"Je ne trouve pas la ville « {city} »."
        place = places[0]
        data = get("https://api.open-meteo.com/v1/forecast",
                   latitude=place["latitude"], longitude=place["longitude"],
                   current="temperature_2m,weather_code", timezone="auto", forecast_days=1,
                   daily="temperature_2m_max,temperature_2m_min,precipitation_probability_max")
        now, day = data["current"], data["daily"]
        rain = day["precipitation_probability_max"][0]
        text = (f"{place['name']} : {now['temperature_2m']:.0f} °C, "
                f"{SKY.get(now['weather_code'], 'temps variable')}.\n"
                f"Entre {day['temperature_2m_min'][0]:.0f} et {day['temperature_2m_max'][0]:.0f} °C")
        return text + (f", pluie : {rain} %." if rain is not None else ".")
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return "Impossible d'obtenir la météo."


class Weather(QObject):
    done = Signal(str)

    def ask(self, city: str):
        threading.Thread(target=lambda: self.done.emit(report(city)), daemon=True).start()
