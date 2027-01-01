"""Voix : reconnaissance locale (Vosk) et synthèse vocale du système."""
import json
import queue

from PySide6.QtCore import QLocale, QObject, QThread, Signal

from core.config import ROOT
from core.speech import STOP, clean

MODEL_DIR = ROOT / "models" / "fr"


class Listener(QThread):
    heard = Signal(str)
    failed = Signal(str)
    stop_heard = Signal()

    def __init__(self):
        super().__init__()
        self.muted = False
        self.model = None

    def run(self):
        try:
            import sounddevice as sd
            import vosk
            if not MODEL_DIR.exists():
                raise RuntimeError("modèle absent, relance installer.bat")
            vosk.SetLogLevel(-1)
            self.model = self.model or vosk.Model(str(MODEL_DIR))
            rate = int(sd.query_devices(kind="input")["default_samplerate"])
            rec = vosk.KaldiRecognizer(self.model, rate)
            chunks = queue.Queue()
            with sd.RawInputStream(samplerate=rate, blocksize=rate // 4, dtype="int16",
                                   channels=1,
                                   callback=lambda data, *_: chunks.put(bytes(data))):
                was_muted = False
                while not self.isInterruptionRequested():
                    data = chunks.get(timeout=3)
                    if was_muted and not self.muted:
                        rec.Reset()  # oublie ce que Luxion vient de dire
                    was_muted = self.muted
                    final = rec.AcceptWaveform(data)
                    raw = rec.Result() if final else rec.PartialResult()
                    text = json.loads(raw).get("text" if final else "partial", "")
                    if self.muted:  # pendant qu'il parle, seul « stop » compte
                        if STOP.search(clean(text)):
                            self.stop_heard.emit()
                            rec.Reset()
                    elif final and text:
                        self.heard.emit(text)
        except Exception as error:  # micro absent, bibliothèque manquante...
            self.failed.emit(f"Micro indisponible : {error}")


class Speaker(QObject):
    speaking = Signal(bool)

    def __init__(self, enabled: bool):
        super().__init__()
        self.enabled = enabled
        self.engine = None
        self.male = False
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech, QVoice
            engines = QTextToSpeech.availableEngines()
            # winrt donne accès à la voix « Paul », sapi souvent seulement à « Hortense »
            for name in sorted(engines, key=lambda e: e != "winrt"):
                if name == "mock":
                    continue
                engine = QTextToSpeech(name, self)
                engine.setLocale(QLocale(QLocale.French, QLocale.France))
                self.engine = self.engine or engine
                men = [v for v in engine.availableVoices()
                       if v.gender() == QVoice.Male or "paul" in v.name().lower()]
                if men:
                    self.engine, self.male = engine, True
                    engine.setVoice(men[0])
                    break
            if self.engine:
                if not self.male:
                    self.engine.setPitch(-0.6)  # secours : voix plus grave
                self.engine.stateChanged.connect(
                    lambda s: self.speaking.emit(s == QTextToSpeech.State.Speaking))
        except (ImportError, RuntimeError):
            pass

    def stop(self):
        if self.engine:
            self.engine.stop()

    def say(self, text: str):
        if self.enabled and self.engine:
            self.engine.say(text)
