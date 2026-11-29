"""Module 11: Text-to-speech in the farmer's language, compressed for low bandwidth.
Primary: Microsoft neural Indic voices via edge-tts. Fallback: Google gTTS."""
import asyncio
import io

from . import audio
from .config import TTS_VOICES


async def _edge(text: str, voice: str) -> bytes:
    import edge_tts
    buf = io.BytesIO()
    async for chunk in edge_tts.Communicate(text, voice, rate="-5%").stream():
        if chunk["type"] == "audio":
            buf.write(chunk["data"])
    return buf.getvalue()


def synthesize(text: str, lang: str) -> tuple[bytes, str]:
    """Returns (ogg_opus_bytes, engine)."""
    try:
        mp3 = asyncio.run(_edge(text, TTS_VOICES.get(lang, TTS_VOICES["hi"])))
        engine = "edge-tts"
    except Exception:
        from gtts import gTTS
        buf = io.BytesIO(); gTTS(text, lang=lang if lang in ("hi", "mr", "en") else "hi").write_to_fp(buf)
        mp3, engine = buf.getvalue(), "gtts"
    return audio.to_opus(mp3), engine


def synthesize_wav(text: str, lang: str) -> bytes:
    """Used by the ASR benchmark to create test audio."""
    mp3 = asyncio.run(_edge(text, TTS_VOICES.get(lang, TTS_VOICES["hi"])))
    return audio.normalize(mp3)
