"""Central settings for the Voice-First Agri Assistant."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
KB_DIR = ROOT / "kb"
RAW_DIR = KB_DIR / "raw"
AUDIO_DIR = DATA / "audio"
CACHE_DIR = DATA / "cache"
DB_PATH = Path(os.getenv("AGRI_DB", DATA / "agri.db"))
QDRANT_PATH = DATA / "qdrant"
EVAL_DIR = ROOT / "eval"
for d in (DATA, AUDIO_DIR, CACHE_DIR, RAW_DIR):
    d.mkdir(parents=True, exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")          # generation, NLU, grounding judge
FAST_MODEL = os.getenv("FAST_MODEL", "gemini-3.5-flash-lite")   # cheap candidate used in benchmarks
ASR_MODEL = os.getenv("ASR_MODEL", "gemini-3.8-flash")
EMBED_LOCAL = "intfloat/multilingual-e5-small"
EMBED_GEMINI = "gemini-embedding-001"
EMBED_ACTIVE = os.getenv("EMBED_ACTIVE", "e5")                   # "e5" or "gemini" – chosen by benchmark
RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
GEN_MODEL = os.getenv("GEN_MODEL", "gemini-3.5-flash")          # chosen by latency/grounding benchmark
GEN_THINKING = int(os.getenv("GEN_THINKING", 0))
NLU_MODEL = os.getenv("NLU_MODEL", FAST_MODEL)
TRANSLATE_MODEL = os.getenv("TRANSLATE_MODEL", FAST_MODEL)
GROUND_MODEL = os.getenv("GROUND_MODEL", FAST_MODEL)

LANGS = {"hi": "Hindi", "mr": "Marathi", "en": "English"}
TTS_VOICES = {"hi": "hi-IN-SwaraNeural", "mr": "mr-IN-AarohiNeural", "en": "en-IN-NeerjaNeural"}

# Live data
DATAGOV_KEY = os.getenv("DATAGOV_API_KEY", "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b")  # public sample key
MANDI_RESOURCE = "9ef84268-d588-465a-a308-a864a43d0070"

# Confidence gate thresholds (tuned on eval/questions.jsonl – see eval/run_eval.py)
ASR_MIN_CONF = float(os.getenv("ASR_MIN_CONF", 0.55))
RERANK_MIN = float(os.getenv("RERANK_MIN", 0.0))      # cross-encoder logit of best passage
GROUNDING_MIN = float(os.getenv("GROUNDING_MIN", 0.8))  # share of answer claims supported
TOP_K = 5

# WhatsApp Cloud API
WA_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
WA_PHONE_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
WA_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "agri-verify-token")
WA_APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")
GRAPH = "https://graph.facebook.com/v21.0"

# Admin roles (bearer tokens). Replace in production.
ROLE_TOKENS = {
    os.getenv("ADMIN_TOKEN", "admin-dev-token"): "admin",
    os.getenv("REVIEWER_TOKEN", "reviewer-dev-token"): "reviewer",
    os.getenv("ANALYST_TOKEN", "analyst-dev-token"): "analyst",
}

HELPLINE = {
    "en": "Kisan Call Centre 1800-180-1551 (toll-free) or your nearest Krishi Vigyan Kendra (KVK)",
    "hi": "किसान कॉल सेंटर 1800-180-1551 (टोल-फ्री) या अपने नज़दीकी कृषि विज्ञान केंद्र (KVK)",
    "mr": "किसान कॉल सेंटर 1800-180-1551 (टोल-फ्री) किंवा जवळचे कृषी विज्ञान केंद्र (KVK)",
}
VOICE_RETENTION_DAYS = int(os.getenv("VOICE_RETENTION_DAYS", 30))
