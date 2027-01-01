"""Voix : reconnaissance locale (Vosk) et synthèse vocale du système."""
import json
import queue
import time

from PySide6.QtCore import QLocale, QObject, QThread, Signal

from core.config import ROOT

MODEL_DIR = ROOT / "models" / "fr"


class Listener(QThread):
    heard = Signal(str)
    failed = Signal(str)

    def __init__(self, continuous: bool = False):
        super().__init__()
        self.continuous = continuous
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
            end = time.monotonic() + 8
            with sd.RawInputStream(samplerate=rate, blocksize=rate // 4, dtype="int16",
                                   channels=1,
                                   callback=lambda data, *_: chunks.put(bytes(data))):
                while not self.isInterruptionRequested():
                    data = chunks.get(timeout=3)
                    if self.muted:  # ne pas s'écouter parler
                        rec.Reset()
                        continue
                    if rec.AcceptWaveform(data):
                        text = json.loads(rec.Result()).get("text", "")
                        if text:
                            self.heard.emit(text)
                            if not self.continuous:
                                return
                    if not self.continuous and time.monotonic() > end:
                        self.heard.emit(json.loads(rec.FinalResult()).get("text", ""))
                        return
        except Exception as error:  # micro absent, bibliothèque manquante...
            self.failed.emit(f"Micro indisponible : {error}")


class Speaker(QObject):
    speaking = Signal(bool)

    def __init__(self, enabled: bool):
        super().__init__()
        self.enabled = enabled
        self.engine = None
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech
            self.engine = QTextToSpeech(self)
            self.engine.setLocale(QLocale(QLocale.French, QLocale.France))
            self.engine.stateChanged.connect(
                lambda s: self.speaking.emit(s == QTextToSpeech.State.Speaking))
        except (ImportError, RuntimeError):
            pass

    def say(self, text: str):
        if self.enabled and self.engine:
            self.engine.say(text)
