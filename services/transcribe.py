"""Seconde écoute, plus précise, avec Whisper. Facultative, tout reste sur le PC."""
import io
import wave

from core.config import ROOT

MODELS = ROOT / "models" / "whisper"


class Transcriber:
    def __init__(self, size: str, words=()):
        self.path = MODELS / size
        self.set_words(words)
        self.model = None
        self.available = (self.path / "model.bin").exists()

    def set_words(self, words):
        """Aide Whisper à écrire correctement les noms propres."""
        self.prompt = "Luxion, Discord, Chrome, Brave, VS Code. " + ", ".join(list(words)[:30])

    def text(self, audio: bytes, rate: int) -> str:
        """Renvoie « » si Whisper ne peut pas : on garde alors la première écoute."""
        if not self.available:
            return ""
        try:
            if self.model is None:
                from faster_whisper import WhisperModel
                self.model = WhisperModel(str(self.path), device="cpu", compute_type="int8")
            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(rate)
                out.writeframes(audio)
            buffer.seek(0)
            segments, _ = self.model.transcribe(
                buffer, language="fr", beam_size=3, initial_prompt=self.prompt,
                condition_on_previous_text=False, vad_filter=True)
            return " ".join(s.text.strip() for s in segments).strip()
        except Exception as error:
            print(f"Whisper indisponible : {error}")
            self.available = False
            return ""
