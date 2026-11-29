"""Module 2: Speech-to-text with language ID and a per-utterance confidence score.
Two engines are benchmarked (eval/bench_asr.py): Gemini (multimodal LLM) and Whisper-small (faster-whisper)."""
from functools import lru_cache

import numpy as np
from pydantic import BaseModel, Field

from . import llm
from .config import ASR_MODEL


class Transcript(BaseModel):
    transcript: str = Field(description="Verbatim transcript in the original script (Devanagari for Hindi/Marathi). "
                                        "Keep English crop/chemical words as spoken.")
    language: str = Field(description="ISO code of the main language: hi, mr, en or other")
    code_mixed: bool
    confidence: float = Field(description="0-1: how sure you are the transcript is word-for-word correct. "
                                          "Lower it for noise, mumbling, cut-off or unclear words.")
    unclear_words: list[str]


ASR_PROMPT = ("You are a speech recogniser for Indian farmers' WhatsApp voice notes (Hindi, Marathi, often mixed "
              "with English crop or chemical names). Transcribe exactly what is said; do not answer or translate. "
              "If the audio has no intelligible speech return an empty transcript with confidence 0.")


def transcribe_gemini(wav: bytes, model: str = ASR_MODEL) -> dict:
    t = llm.generate_json([llm.audio_part(wav), ASR_PROMPT], Transcript, model=model, temperature=0.0)
    d = t.model_dump(); d["engine"] = f"gemini:{model}"
    d["confidence"] = float(np.clip(d["confidence"], 0, 1)) if d["transcript"].strip() else 0.0
    return d


@lru_cache
def _whisper():
    from faster_whisper import WhisperModel
    return WhisperModel("small", device="cpu", compute_type="int8")


def _wav_to_float(wav: bytes) -> np.ndarray:
    """Our audio is already 16 kHz mono PCM16 WAV (audio.normalize), so decode it directly to float32 samples."""
    import io
    import wave
    with wave.open(io.BytesIO(wav)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def transcribe_whisper(wav: bytes, language: str | None = None) -> dict:
    segs, info = _whisper().transcribe(_wav_to_float(wav), language=language, vad_filter=True, beam_size=5)
    segs = list(segs)
    text = " ".join(s.text.strip() for s in segs)
    conf = float(np.exp(np.mean([s.avg_logprob for s in segs]))) if segs else 0.0
    return {"transcript": text, "language": info.language, "code_mixed": False, "confidence": conf,
            "unclear_words": [], "engine": "whisper-small"}


def transcribe(wav: bytes, engine: str = "gemini") -> dict:
    return transcribe_whisper(wav) if engine == "whisper" else transcribe_gemini(wav)
