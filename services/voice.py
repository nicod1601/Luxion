"""Voix : reconnaissance locale (Vosk), et sa voix à lui.

Pour chaque phrase : ton enregistrement s'il existe, sinon le moteur choisi
(« naturelle » en ligne, « locale » Piper, ou « windows »).
"""
import array
import json
import math
import queue
import tempfile
import threading
from pathlib import Path

from PySide6.QtCore import QLocale, QObject, QThread, QUrl, Signal

from core.config import ROOT
from core.speech import STOP, clean
from services import clips, speech_model

TOM = ROOT / "models" / "voix" / "fr_FR-tom-medium.onnx"
MODES = ("naturelle", "locale", "windows")
NATURAL_VOICE = "fr-FR-RemyMultilingualNeural"


def synthesize_online(text: str, voice: str, rate: float, path: Path):
    """Voix neuronale de Microsoft Edge : le texte est envoyé à Microsoft."""
    import edge_tts
    edge_tts.Communicate(text, voice, rate=f"{round((rate - 1) * 100):+d}%",
                         connect_timeout=5, receive_timeout=15).save_sync(str(path))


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
    status = Signal(str)    # préparation ou réparation du modèle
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
            vosk.SetLogLevel(-1)
            self.model = self.model or speech_model.load(vosk.Model, self.status.emit)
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
    notice = Signal(str)  # à afficher sans le dire
    _state = Signal(bool)  # depuis le fil audio vers l'interface
    _fallback = Signal(str)
    _ready = Signal(int, str, str)  # numéro, fichier son, texte
    _offline = Signal(int, str)  # numéro, texte

    def __init__(self, enabled: bool, rate: float = 1.0, mode: str = "locale",
                 voice: str = NATURAL_VOICE):
        super().__init__()
        self.enabled = enabled
        self.rate = rate
        self.mode = mode if mode in MODES else "locale"
        self.voice = voice or NATURAL_VOICE
        self.player = None
        self.temporary = None  # fichier son de la phrase en ligne
        self.warned = False
        self.engine = None
        self.male = False
        self.piper = None
        self.generation = 0  # change à chaque « stop »
        self.texts = queue.Queue()
        self._state.connect(self._relay)
        self._fallback.connect(self._windows_say)
        self._ready.connect(self._play_online)
        self._offline.connect(self._no_network)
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
        # un peu plus de variation dans l'intonation et le rythme qu'avec les réglages
        # d'origine, et une respiration entre les phrases : moins « récité »
        speed = SynthesisConfig(length_scale=1.04 / self.rate, noise_scale=0.75,
                                noise_w_scale=0.95, sentence_silence=0.25)
        for chunk in self.piper.synthesize(text, syn_config=speed):
            data, step = chunk.audio_int16_bytes, chunk.sample_rate // 10 * 2
            with sd.RawOutputStream(samplerate=chunk.sample_rate, channels=1,
                                    dtype="int16") as out:
                self._state.emit(True)
                for i in range(0, len(data), step):  # par 0,1 s, pour pouvoir couper
                    if generation != self.generation:
                        return
                    out.write(data[i:i + step])

    # --- fichiers son (enregistrements et voix en ligne)
    def _player(self):
        if self.player is None:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
            self.player = QMediaPlayer(self)
            self.player.setAudioOutput(QAudioOutput(self))
            self.player.playbackStateChanged.connect(
                lambda state: self.speaking.emit(state == QMediaPlayer.PlayingState))
        return self.player

    def _play_file(self, path):
        player = self._player()
        player.setSource(QUrl.fromLocalFile(str(path)))
        player.play()

    def _forget_temporary(self):
        if self.temporary:
            try:
                Path(self.temporary).unlink(missing_ok=True)
                self.temporary = None
            except OSError:  # encore ouvert : on réessaiera
                pass

    def _play_online(self, generation: int, path: str, text: str):
        if generation != self.generation:  # dépassée par une autre phrase
            Path(path).unlink(missing_ok=True)
            return
        self.temporary = path
        self._play_file(path)

    def _fetch(self, generation: int, text: str, voice: str, rate: float):
        path = Path(tempfile.gettempdir()) / f"luxion-voix-{id(self)}-{generation}.mp3"
        try:
            synthesize_online(text, voice, rate, path)
            self._ready.emit(generation, str(path), text)
        except Exception as error:  # pas de réseau, edge-tts absent…
            print(f"Voix naturelle indisponible : {error}")
            path.unlink(missing_ok=True)
            self._offline.emit(generation, text)

    def _no_network(self, generation: int, text: str):
        if not self.warned:
            self.warned = True
            self.notice.emit("Voix naturelle indisponible, j'utilise la voix du PC.")
        if generation == self.generation:
            self._local(text)

    def _local(self, text: str):
        if self.use_tom:
            self.texts.put((self.generation, text))
        else:
            self._windows_say(text)

    def set_mode(self, mode: str):
        self.stop()
        self.mode, self.warned = mode, False

    def description(self) -> str:
        """La voix réellement utilisée."""
        if self.mode == "naturelle":
            return "La voix naturelle, en ligne."
        if self.mode == "locale" and self.use_tom:
            return "La voix Tom, sur ton PC."
        why = " La voix Tom n'est pas installée." if self.mode == "locale" else ""
        return "La voix de Windows." + why

    def stop(self):
        self.generation += 1
        if self.engine:
            self.engine.stop()
        if self.player:
            self.player.stop()
            self.player.setSource(QUrl())  # libère le fichier
        self._forget_temporary()

    def say(self, text: str):
        if not self.enabled:
            return
        self.stop()  # la nouvelle phrase remplace l'ancienne
        recorded = clips.find(text)
        if recorded:
            self._play_file(recorded)
        elif self.mode == "naturelle":
            threading.Thread(target=self._fetch, daemon=True,
                             args=(self.generation, text, self.voice, self.rate)).start()
        elif self.mode == "locale":
            self._local(text)
        else:
            self._windows_say(text)
