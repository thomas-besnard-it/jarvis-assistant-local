import time
import requests

URL_TTS = "http://127.0.0.1:8000/v1/audio/speech"
URL_STT = "http://127.0.0.1:8000/v1/audio/transcriptions"
TEXTE = "Bonjour Monsieur, je suis Jarvis, votre majordome numérique."
BASE = {"model": "speaches-ai/piper-fr_FR-siwis-medium", "voice": "siwis", "input": TEXTE}


def chrono_tts(nom, options):
    debut = time.perf_counter()
    r = requests.post(URL_TTS, json={**BASE, **options}, timeout=180)
    r.raise_for_status()
    print(f"{nom:32s} {time.perf_counter() - debut:5.2f} s")
    return r.content


# Chaque variante est lancée 2 fois : si la 2e est bien plus rapide,
# la lenteur vient d'un chargement, pas du calcul lui-même.
for essai in (1, 2):
    chrono_tts(f"PCM 22050 Hz (essai {essai})", {"response_format": "pcm", "sample_rate": 22050})
for essai in (1, 2):
    chrono_tts(f"PCM sans fréquence (essai {essai})", {"response_format": "pcm"})
for essai in (1, 2):
    mp3 = chrono_tts(f"MP3 (essai {essai})", {"response_format": "mp3"})

# Whisper, 3 fois de suite sur le même MP3
for essai in (1, 2, 3):
    debut = time.perf_counter()
    r = requests.post(
        URL_STT,
        files={"file": ("test.mp3", mp3, "audio/mpeg")},
        data={"model": "deepdml/faster-whisper-large-v3-turbo-ct2", "language": "fr"},
        timeout=180,
    )
    r.raise_for_status()
    print(f"{'Whisper (essai ' + str(essai) + ')':32s} {time.perf_counter() - debut:5.2f} s")