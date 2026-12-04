import hashlib
import re
from pathlib import Path
from typing import Tuple

from app.config import get_settings


def clean_text_for_speech(text: str) -> str:
    """Strip markdown syntax and code fences so TTS sounds like natural spoken comedy."""
    cleaned = re.sub(r"```[\s\S]*?```", " Check the patch on screen. ", text)
    cleaned = cleaned.replace("`", "")
    cleaned = re.sub(r"[*_#>~]+", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:1200]


def synthesize_speech(text: str, agent: str) -> Tuple[Path, str]:
    """
    Generate speech audio for the given agent ('rex' or 'nova') and cache by content hash.
    Uses pyttsx3 offline Windows SAPI5 voices first (distinct voice + rate per agent),
    with gTTS MP3 fallback when online.
    """
    settings = get_settings()
    spoken = clean_text_for_speech(text)
    if not spoken:
        spoken = "No comment."

    digest = hashlib.sha256(f"{agent}:{spoken}".encode("utf-8")).hexdigest()[:20]
    cache_dir = Path(settings.tts_cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    wav_path = cache_dir / f"{agent}_{digest}.wav"
    mp3_path = cache_dir / f"{agent}_{digest}.mp3"

    if wav_path.exists() and wav_path.stat().st_size > 200:
        return wav_path, "audio/wav"
    if mp3_path.exists() and mp3_path.stat().st_size > 200:
        return mp3_path, "audio/mpeg"

    # Attempt offline SAPI5 / pyttsx3 synthesis first (with writable comtypes gen_dir)
    coinit = None
    try:
        try:
            import pythoncom

            pythoncom.CoInitialize()
            coinit = pythoncom
        except Exception:
            pass

        try:
            import comtypes.client
            import comtypes.gen

            comtypes_gen = cache_dir / "comtypes_gen"
            comtypes_gen.mkdir(parents=True, exist_ok=True)
            comtypes.client.gen_dir = str(comtypes_gen)
            comtypes.gen.__path__ = [str(comtypes_gen)]
        except Exception:
            pass

        import pyttsx3

        engine = pyttsx3.init()
        voices = engine.getProperty("voices") or []
        if agent == "rex":
            if voices:
                engine.setProperty("voice", voices[0].id)
            engine.setProperty("rate", 172)
        else:
            if len(voices) > 1:
                engine.setProperty("voice", voices[1].id)
            elif voices:
                engine.setProperty("voice", voices[0].id)
            engine.setProperty("rate", 196)

        engine.save_to_file(spoken, str(wav_path))
        engine.runAndWait()
        engine.stop()

        if wav_path.exists() and wav_path.stat().st_size > 200:
            return wav_path, "audio/wav"
    except Exception:
        pass
    finally:
        if coinit is not None:
            try:
                coinit.CoUninitialize()
            except Exception:
                pass

    # Fallback to gTTS MP3 synthesis
    try:
        from gtts import gTTS

        tld = "co.uk" if agent == "rex" else "com"
        tts = gTTS(text=spoken, lang="en", tld=tld, slow=False)
        tts.save(str(mp3_path))
        if mp3_path.exists() and mp3_path.stat().st_size > 200:
            return mp3_path, "audio/mpeg"
    except Exception as exc:
        raise RuntimeError(f"TTS synthesis unavailable: {exc}") from exc

    raise RuntimeError("Failed to synthesize TTS audio.")
