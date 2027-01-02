"""Voix : reconnaissance locale (Vosk) et synthèse vocale du système."""
import array
import json
import math
import queue
import threading

from PySide6.QtCore import QLocale, QObject, QThread, Signal

from core.config import ROOT
from core.speech import STOP, clean

MODEL_DIR = ROOT / "models" / "fr"
TOM = ROOT / "models" / "voix" / "fr_FR-tom-medium.onnx"


def volume(data: bytes) -> int:
    """Niveau sonore de 0 à 100 d'un bloc audio 16 bits."""
    samples = array.array("h", data)
    if not samples:
        return 0
    loudness = (sum(s * s for s in samples) / len(samples)) ** 0.5 / 32768
    # échelle en décibels : -60 dB -> 0, -10 dB -> 100
    return max(0, min(100, int((20 * math.log10(loudness + 1e-9) + 60) * 2)))


def microphones(sd) -> list:
    """Noms des micros, sans doublons (Windows les liste une fois par pilote)."""
    hostapi = sd.query_devices(kind="input")["hostapi"]
    return list(dict.fromkeys(d["name"] for d in sd.query_devices()
                              if d["max_input_channels"] > 0 and d["hostapi"] == hostapi))


def find_device(sd, name: str):
    """Numéro du micro choisi, ou None pour celui de Windows."""
    if not name:
        return None
    hostapi = sd.query_devices(kind="input")["hostapi"]
    return next((i for i, d in enumerate(sd.query_devices()) if d["name"] == name
                 and d["max_input_channels"] > 0 and d["hostapi"] == hostapi), None)


class Listener(QThread):
    heard = Signal(str, str)  # première écoute, écoute précise (ou « »)
    failed = Signal(str)
    stop_heard = Signal()
    level = Signal(int)     # volume 0-100, seulement pendant un test
    partial = Signal(str)   # ce qui est en train d'être compris, pendant un test

    def __init__(self, transcriber=None, wants_precision=lambda text: False):
        super().__init__()
        self.muted = False
        self.testing = False
        self.device = ""  # nom du micro ; vide : celui de Windows
        self.model = None
        self.transcriber = transcriber
        self.wants_precision = wants_precision

    def run(self):
        try:
            import sounddevice as sd
            import vosk
            if not MODEL_DIR.exists():
                raise RuntimeError("modèle absent, relance installer.bat")
            vosk.SetLogLevel(-1)
            self.model = self.model or vosk.Model(str(MODEL_DIR))
            device = find_device(sd, self.device)
            rate = int(sd.query_devices(device, "input")["default_samplerate"])
            rec = vosk.KaldiRecognizer(self.model, rate)
            chunks = queue.Queue()
            with sd.RawInputStream(samplerate=rate, blocksize=rate // 4, dtype="int16",
                                   channels=1, device=device,
                                   callback=lambda data, *_: chunks.put(bytes(data))):
                was_muted = False
                audio = bytearray()
                while not self.isInterruptionRequested():
                    data = chunks.get(timeout=3)
                    if was_muted and not self.muted:
                        rec.Reset()  # oublie ce que Luxion vient de dire
                        audio.clear()
                    was_muted = self.muted
                    if self.testing:
                        self.level.emit(volume(data))
                    audio += data
                    del audio[:-rate * 2 * 15]  # 15 s au plus, en mémoire seulement
                    final = rec.AcceptWaveform(data)
                    raw = rec.Result() if final else rec.PartialResult()
                    text = json.loads(raw).get("text" if final else "partial", "")
                    if self.testing and not final:
                        self.partial.emit(text)
                    if self.muted:  # pendant qu'il parle, seul « stop » compte
                        if STOP.search(clean(text)):
                            self.stop_heard.emit()
                            rec.Reset()
                    elif final and text:
                        precise = ""
                        if self.transcriber and self.wants_precision(text):
                            precise = self.transcriber.text(bytes(audio), rate)
                        self.heard.emit(text, precise)
                    if final:
                        audio.clear()
        except Exception as error:  # micro absent, bibliothèque manquante...
            self.failed.emit(f"Micro indisponible : {error}")


class Speaker(QObject):
    speaking = Signal(bool)
    _state = Signal(bool)  # depuis le fil audio vers l'interface
    _fallback = Signal(str)

    def __init__(self, enabled: bool, rate: float = 1.0):
        super().__init__()
        self.enabled = enabled
        self.rate = rate
        self.engine = None
        self.male = False
        self.piper = None
        self.generation = 0  # change à chaque « stop »
        self.texts = queue.Queue()
        self._state.connect(self._relay)
        self._fallback.connect(self._windows_say)
        self.use_tom = TOM.exists() and TOM.with_name(TOM.name + ".json").exists()
        if self.use_tom:
            threading.Thread(target=self._run, daemon=True).start()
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
                self.engine.setRate(self.rate - 1)
                self.engine.stateChanged.connect(
                    lambda s: self.speaking.emit(s == QTextToSpeech.State.Speaking))
        except (ImportError, RuntimeError):
            pass

    def _relay(self, active: bool):
        self.speaking.emit(active)

    def _windows_say(self, text: str):
        if self.engine:
            self.engine.say(text)

    def change_rate(self, step: float):
        self.rate = min(1.6, max(0.7, self.rate + step))
        if self.engine:
            self.engine.setRate(self.rate - 1)

    def _run(self):
        try:  # chargée d'avance : la première phrase part plus vite
            from piper_tts import PiperVoice
            self.piper = PiperVoice.load(TOM)
        except Exception as error:
            print(f"Voix Tom pas encore chargée : {error}")
        while True:
            generation, text = self.texts.get()
            if generation != self.generation:
                continue
            try:
                self._play(generation, text)
            except Exception as error:  # Piper absent ou cassé : voix Windows
                print(f"Voix Tom indisponible : {error}")
                self.use_tom = False
                self._fallback.emit(text)
            finally:
                self._state.emit(False)

    def _play(self, generation: int, text: str):
        import sounddevice as sd
        from piper_tts import PiperVoice, SynthesisConfig
        self.piper = self.piper or PiperVoice.load(TOM)
        speed = SynthesisConfig(length_scale=1 / self.rate)
        for chunk in self.piper.synthesize(text, syn_config=speed):
            data, step = chunk.audio_int16_bytes, chunk.sample_rate // 10 * 2
            with sd.RawOutputStream(samplerate=chunk.sample_rate, channels=1,
                                    dtype="int16") as out:
                self._state.emit(True)
                for i in range(0, len(data), step):  # par 0,1 s, pour pouvoir couper
                    if generation != self.generation:
                        return
                    out.write(data[i:i + step])

    def stop(self):
        self.generation += 1
        if self.engine:
            self.engine.stop()

    def say(self, text: str):
        if not self.enabled:
            return
        if self.use_tom:
            self.stop()  # la nouvelle phrase remplace l'ancienne
            self.texts.put((self.generation, text))
        else:
            self._windows_say(text)
