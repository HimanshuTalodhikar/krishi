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
| `web/` | Farmer chat UI (`/?lang=mr&ask=...` demo links) and admin console |
| `eval/` | 66-question gold set; end-to-end, retrieval, ASR and translation benchmarks with results |
| `tests/` | Unit and API tests (chunker, RRF, gate rules, WhatsApp handling, admin roles) |
| `kb/` | Source register and glossary (documents are downloaded locally, see `kb/README.md`) |

## Run
```bash
make setup                      # Python 3.12 venv + dependencies (also needs ffmpeg on PATH)
cp .env.example .env            # add GEMINI_API_KEY
make kb                         # download documents in kb/sources.json, then parse, chunk, embed and index them
make run                        # farmer app http://localhost:8000  ·  admin http://localhost:8000/admin  ·  API docs /docs
make test                       # unit + API tests
make eval                       # retrieval, translation, ASR and end-to-end benchmarks -> eval/*.json
make report                     # rebuild figures and the PDF report
```
Docker: `docker build -t krishi . && docker run -p 8000:8000 --env-file .env krishi`

### WhatsApp
Set `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN` and `WHATSAPP_APP_SECRET`, then register
`https://<public-host>/webhook/whatsapp` in the Meta app dashboard. Without credentials the webhook runs in **dry-run**
mode: it processes the message and returns the replies it would have sent:
```bash
curl -s localhost:8000/webhook/whatsapp -H 'Content-Type: application/json' -d '{"entry":[{"changes":[{"value":{"messages":[
 {"id":"wamid.1","from":"919800000001","type":"text","text":{"body":"पीएम किसान में कितने पैसे मिलते हैं?"}}]}}]}]}'
```

### Admin console roles
`admin-dev-token` (everything), `reviewer-dev-token` (approve documents, expert review) and `analyst-dev-token` (read-only
dashboards). Change these in `.env`.

## Key results (measured, 66-question evaluation set)
| Metric | Result | Target |
|---|---|---|
| Retrieval Recall@5 (in pipeline / best benchmark config) | 90.2% / 97.6% | ≥ 85% |
| Faithfulness (independent judge) | 94.0% | ≥ 90% |
| Correct refusal (unanswerable, unsafe, adversarial) | 94.7% | ≥ 90% |
| Answer rate on answerable questions | 97.8% | – |
| Latency p50 / p90 (text in → voice out) | 9.51 s / 12.26 s | < 15 s |
| ASR WER, Gemini (Hindi / Marathi, synthetic speech) | 1.3% / 8.0% | baseline |
| Translation chrF++ with glossary (Hindi / Marathi) | 71.2 / 66.6 | native review |

22 of 22 tests pass. Details are in `eval/*.json` and Section 7 of the report.

Author: Kshitij Kumbhar (PRN 202301040119)
