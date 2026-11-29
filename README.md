# Krishi Mitra – Voice-First Multilingual Agricultural Assistant

A voice-first assistant for Indian farmers. A farmer sends a spoken question in **Hindi or Marathi** (WhatsApp voice note
or web app). The assistant gives a short, **source-cited** spoken answer drawn from verified agricultural documents and
live data (mandi prices, weather). It **declines to answer** when its evidence or confidence is too low.

Report: [`report/Krishi_Mitra_Voice_Agri_Assistant_Report.pdf`](report/Krishi_Mitra_Voice_Agri_Assistant_Report.pdf)

## Pipeline
```
voice note → ffmpeg 16 kHz + VAD → ASR (Gemini / Whisper) → language, intent, entities, English query
   ├─ crop advice / pests / schemes → hybrid retrieval (Qdrant dense + BM25 → RRF → cross-encoder rerank)
   └─ mandi price / weather         → live tools (Agmarknet via data.gov.in, Open-Meteo)
→ grounded answer (evidence only, source named) → claim-level grounding check ∥ glossary-constrained translation
→ confidence gate (answer / ask to repeat / refuse + Kisan Call Centre referral) → neural Indic TTS (Opus 20 kbps)
```

## Layout
| Path | What it does |
|---|---|
| `agri/audio.py`, `agri/whatsapp.py` | Audio normalisation; WhatsApp Cloud API webhook (signature, dedupe, retries, consent, STOP) |
| `agri/asr.py`, `agri/tts.py` | Speech-to-text with confidence; text-to-speech |
| `agri/nlu.py`, `agri/translate.py`, `agri/glossary.py` | Language/intent/entities; translation with the trilingual glossary |
| `agri/ingest.py`, `agri/index.py`, `agri/retrieve.py` | Ingestion (chunking, metadata, versions, approval); vector + BM25 index; hybrid retrieval |
| `agri/tools.py` | Mandi price and weather tools with caching and "data as of" dates |
| `agri/generate.py`, `agri/gate.py`, `agri/messages.py` | Grounded generation and grounding check; confidence gate; fixed multilingual messages |
| `agri/pipeline.py` | End-to-end orchestration and logging |
| `server.py` | FastAPI app: `/` farmer app, `/admin` console, `/api/*`, `/webhook/whatsapp`, `/metrics`, `/docs` |
| `web/` | Farmer chat UI, admin console, `web/demo/` screenshot pages with example responses |
| `eval/` | 66-question gold set, retrieval and translation benchmarks, results |
| `tests/` | Unit tests (chunker, RRF, gate rules, WhatsApp handling) |
| `kb/` | Source register and glossary (documents are downloaded locally, see `kb/README.md`) |

## Run
```bash
uv venv -p 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt   # also needs ffmpeg
cp .env.example .env            # add GEMINI_API_KEY
# download documents listed in kb/sources.json into kb/raw/, then:
.venv/bin/python -m agri.ingest --approve-all
.venv/bin/uvicorn server:app --port 8000     # farmer app http://localhost:8000  ·  admin http://localhost:8000/admin
.venv/bin/python -m pytest tests            # 18 tests
.venv/bin/python -m eval.bench_retrieval    # Recall@5 / MRR benchmark
```

## Key results
- Retrieval Recall@5 of **97.6%** (MRR 0.872) on 41 gold questions (target 85%), using Gemini embeddings with dense search on both the translated and the original query.
- Latency reduced from about 49 s to about 10 s for text and about 12.5 s for voice.
- 18 of 18 unit tests pass.

Author: Kshitij Kumbhar (PRN 202301040119)
