"""Enregistre une vraie voix (la tienne, ou celle d'un ami qui est d'accord).

    .venv\\Scripts\\python enregistrer_voix.py
Pour chaque phrase : Entrée pour commencer, Entrée pour arrêter, « p » pour passer.
"""
import wave

from services.clips import FOLDER, PHRASES, slug

RATE = 44100


def main():
    import sounddevice as sd
    FOLDER.mkdir(exist_ok=True)
    print("Les phrases déjà enregistrées sont sautées. Ctrl+C pour arrêter.\n")
    for phrase in PHRASES:
        path = FOLDER / f"{slug(phrase)}.wav"
        if path.exists():
            continue
        if input(f"« {phrase} »  [Entrée = enregistrer, p = passer] ").strip().lower() == "p":
            continue
        audio = bytearray()
        with sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16",
                               callback=lambda data, *_: audio.extend(bytes(data))):
            input("   … parle, puis Entrée ")
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(RATE)
            out.writeframes(bytes(audio))
    print(f"\nTerminé. Les fichiers sont dans {FOLDER}.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nArrêté.")
