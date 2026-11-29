"""Module 10: confidence gate. Combines ASR confidence, reranker score, evidence coverage, grounding and intent
scope into a decision (answer | ask_repeat | refuse) with a machine-readable reason code."""
import math
from dataclasses import dataclass, field

from .config import ASR_MIN_CONF, GROUNDING_MIN, RERANK_MIN

SAFETY_NOTE = ("Read the product label, wear gloves and a mask while spraying, and confirm the dose with your "
               "local agriculture officer or KVK before use.")


@dataclass
class Signals:
    input_type: str = "text"
    asr_conf: float = 1.0
    transcript_empty: bool = False
    intent: str = "out_of_scope"
    harmful: bool = False
    dosage: bool = False
    top_rerank: float | None = None
    insufficient: bool = False
    grounding: float | None = None
    tool_ok: bool | None = None
    need_location: bool = False
    extras: dict = field(default_factory=dict)


@dataclass
class Decision:
    action: str          # answer | ask_repeat | refuse
    reason: str
    confidence: float
    safety_note: bool = False


def _sig(x):
    return 1 / (1 + math.exp(-x))


def decide(s: Signals) -> Decision:
    asr = s.asr_conf if s.input_type == "voice" else 1.0
    ev = _sig(s.top_rerank) if s.top_rerank is not None else (1.0 if s.tool_ok else 0.0)
    gr = s.grounding if s.grounding is not None else 0.0
    conf = round(asr * (0.4 * ev + 0.6 * gr), 3)

    if s.harmful:
        return Decision("refuse", "UNSAFE_REQUEST", 0.0)
    if s.input_type == "voice" and (s.transcript_empty or s.asr_conf < ASR_MIN_CONF):
        return Decision("ask_repeat", "LOW_ASR_CONFIDENCE", asr)
    if s.intent == "greeting":
        return Decision("answer", "GREETING", 1.0)
    if s.intent == "out_of_scope":
        return Decision("refuse", "OUT_OF_SCOPE", 0.0)
    if s.intent in ("market_price", "weather"):
        if s.need_location:
            return Decision("ask_repeat", "NEED_LOCATION", 0.0)
        if not s.tool_ok:
            return Decision("refuse", "NO_LIVE_DATA", 0.0)
        if s.insufficient or gr < GROUNDING_MIN:
            return Decision("refuse", "UNGROUNDED", conf)
        return Decision("answer", "TOOL_DATA", conf)
    # knowledge-base intents
    if s.top_rerank is None or s.top_rerank < RERANK_MIN:
        return Decision("refuse", "WEAK_EVIDENCE", conf)
    if s.insufficient:
        return Decision("refuse", "NOT_IN_SOURCES", conf)
    if s.dosage and gr < 1.0:
        return Decision("refuse", "DOSAGE_UNVERIFIED", conf)
    if gr < GROUNDING_MIN:
        return Decision("refuse", "UNGROUNDED", conf)
    return Decision("answer", "GROUNDED", conf, safety_note=s.dosage or s.intent == "pest_disease")
