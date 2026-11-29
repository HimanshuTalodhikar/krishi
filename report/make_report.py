import json
from pathlib import Path

import matplotlib
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer,
                                Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parent.parent
SH = ROOT / "report" / "shots"
FD = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
for n, f in [("DV", "DejaVuSans.ttf"), ("DVB", "DejaVuSans-Bold.ttf"), ("DVI", "DejaVuSans-Oblique.ttf"), ("DVM", "DejaVuSansMono.ttf")]:
    pdfmetrics.registerFont(TTFont(n, FD / f))
registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVB")

G = colors.HexColor("#1f6f43"); INK = colors.HexColor("#1f2937"); MUT = colors.HexColor("#6b7280")
S = {"body": ParagraphStyle("body", fontName="DV", fontSize=9.6, leading=13.8, alignment=TA_JUSTIFY, textColor=INK, spaceAfter=5),
     "h1": ParagraphStyle("h1", fontName="DVB", fontSize=15.5, leading=20, textColor=G, spaceBefore=4, spaceAfter=8),
     "h2": ParagraphStyle("h2", fontName="DVB", fontSize=11.3, leading=15, textColor=INK, spaceBefore=8, spaceAfter=4),
     "cap": ParagraphStyle("cap", fontName="DVI", fontSize=8.2, leading=11, textColor=MUT, alignment=TA_CENTER, spaceAfter=9),
     "bul": ParagraphStyle("bul", fontName="DV", fontSize=9.6, leading=13.4, leftIndent=13, bulletIndent=3, textColor=INK, spaceAfter=2),
     "code": ParagraphStyle("code", fontName="DVM", fontSize=7.8, leading=10.2, backColor=colors.HexColor("#f3f4f6"), borderPadding=5, spaceAfter=9),
     "cell": ParagraphStyle("cell", fontName="DV", fontSize=8, leading=10.4, textColor=INK),
     "cellb": ParagraphStyle("cellb", fontName="DVB", fontSize=8, leading=10.4, textColor=colors.white),
     "c1": ParagraphStyle("c1", fontName="DVB", fontSize=15.5, leading=30, textColor=G, spaceAfter=4),
     "c2": ParagraphStyle("c2", fontName="DVB", fontSize=11.3, leading=18, textColor=INK, spaceAfter=6),
     "quote": ParagraphStyle("q", fontName="DVI", fontSize=9.6, leading=13.8, leftIndent=14, rightIndent=14, textColor=INK,
                             backColor=colors.HexColor("#eef6f0"), borderPadding=7, spaceBefore=4, spaceAfter=10)}


class Doc(SimpleDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            k = f"k{id(f)}"; self.canv.bookmarkPage(k)
            self.notify("TOCEntry", (0 if f.style.name == "h1" else 1, f.getPlainText(), self.page, k))


P = lambda t, s="body": Paragraph(t, S[s])
H1 = lambda t: P(t, "h1"); H2 = lambda t: P(t, "h2")
B = lambda items: [Paragraph(i, S["bul"], bulletText="•") for i in items]


def fig(name, w, cap):
    img = Image(str(SH / name)); r = img.imageHeight / img.imageWidth
    img.drawWidth, img.drawHeight = w * cm, w * cm * r
    return [KeepTogether([img, P(cap, "cap")])]


def T(rows, widths, header=True, bg=G):
    data = [[Paragraph(str(c), S["cellb" if header and i == 0 else "cell"]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#d1d5db")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f8f5")]),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header: st.append(("BACKGROUND", (0, 0), (-1, 0), bg))
    t.setStyle(TableStyle(st)); return [t, Spacer(1, 8)]


def footer(c, d):
    c.saveState(); c.setFont("DV", 7.5); c.setFillColor(MUT)
    c.drawString(2 * cm, 1.2 * cm, "Krishi Mitra  |  Kshitij Kumbhar (PRN 202301040119)  |  github.com/HimanshuTalodhikar/krishi")
    c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {d.page}"); c.restoreState()


def main():
    rb = json.loads((ROOT / "eval/retrieval_bench.json").read_text())
    reg = json.loads((ROOT / "kb/sources.json").read_text())
    s = []
    # ---------------- cover
    s += [Spacer(1, 2.2 * cm), P("<font size=26 color='#1f6f43'><b>Krishi Mitra</b></font>", "c1"),
          P("<font size=14.5><b>Voice-First Multilingual Agricultural Assistant</b></font>", "c2"),
          P("<font size=11>Design, implementation and evaluation of a source-grounded, safety-gated voice assistant for "
            "Indian farmers in Hindi and Marathi, delivered over WhatsApp and the web.</font>"), Spacer(1, .9 * cm)]
    s += T([["Submitted by", "Kshitij Kumbhar"], ["PRN", "202301040119"],
            ["Problem statement", "Voice-First Multilingual Agricultural Assistant – Problem Statement and Technical Blueprint "
                                  "(Sagveek Technologies Pvt. Ltd., 16 Nov 2026)"],
            ["Source code", "<link href='https://github.com/HimanshuTalodhikar/krishi' color='#1f6f43'><u>https://github.com/HimanshuTalodhikar/krishi</u></link>"],
            ["Date of submission", "30 November 2026"]], [4.5, 12], header=False)
    s += [Spacer(1, .5 * cm)] + fig("farmer_cotton.png", 13.5, "The farmer app answering a Marathi question about pink "
                                    "bollworm in cotton, with the pipeline trace on the right.")
    s.append(PageBreak())
    toc = TableOfContents(); toc.levelStyles = [ParagraphStyle("t0", fontName="DVB", fontSize=10, leading=15),
                                                ParagraphStyle("t1", fontName="DV", fontSize=8.8, leading=12, leftIndent=14)]
    s += [P("<b>Contents</b>", "c1"), toc, PageBreak()]

    # ---------------- 1
    s += [H1("1. Introduction and Problem Statement"), H2("1.1 Background"),
          P("Farm decisions such as which pesticide to apply, when to sell, or which government scheme to apply for depend on "
            "timely, accurate information. That information exists, but it is locked in long English PDFs, scattered scheme "
            "circulars and separate price portals. Many farmers prefer speaking to typing, use Hindi, Marathi or other regional "
            "languages, and have slow or intermittent internet. Helplines have limited hours, and generic chatbots can invent "
            "doses or scheme rules. In agriculture a wrong answer has real cost: crop loss, chemical misuse or a missed deadline. "
            "The assistant should therefore say “I don't know” rather than guess."),
          H2("1.2 Formal problem statement"),
          P("Design and develop a voice-first, multilingual assistant for Indian farmers that accepts spoken questions in "
            "selected Indic languages, retrieves answers from verified agricultural knowledge sources and live data services, "
            "generates a short, simple, source-cited response in the farmer's language, and speaks it back, while working over "
            "low-bandwidth channels such as WhatsApp voice notes and declining to answer when its evidence or confidence is "
            "insufficient.", "quote"),
          H2("1.3 Objectives and how this project meets them")]
    s += T([["#", "Objective", "Delivered in this project"],
            ["1", "Spoken input and output in at least two Indic languages", "Hindi and Marathi voice in and voice out (English also works). "
             "New languages are a configuration change: glossary columns, TTS voice and fixed messages."],
            ["2", "Crop advice, schemes, market prices, weather", "Seven intents routed to the knowledge base or to live tools "
             "(Agmarknet prices, Open-Meteo weather)"],
            ["3", "Every factual answer grounded in a retrievable source", "Evidence-only generation, publisher named in the "
             "spoken answer, source chips and a 'data as of' date in the text copy"],
            ["4", "Short and usable on a basic phone and a weak connection", "Answers of at most 45 words, an Opus 20 kbps voice "
             "note (about 35–60 KB) and an optional text copy"],
            ["5", "Detect low confidence and refuse safely", "A confidence gate with 10 reason codes, fixed human-written refusals "
             "pointing to the Kisan Call Centre or a KVK, and strict dosage rules"],
            ["6", "Measurable quality", "A 66-question evaluation set, a retrieval benchmark (16 configurations), model and "
             "latency benchmarks, 18 automated tests and a live dashboard"]], [.7, 5.4, 10.9])
    s += [H2("1.4 Scope"),
          P("<b>In scope (v1):</b> voice and text over WhatsApp (webhook-ready) and a web app; Hindi and Marathi; a knowledge "
            "base of crop guides, pest advisories and scheme documents; live mandi prices and weather; confidence-based fallback, "
            "logging, expert review and an evaluation dashboard. <b>Out of scope:</b> image-based disease diagnosis, financial "
            "transactions, fully offline use, and IVR/feature phones (future scope). <b>Target users:</b> smallholder and "
            "marginal farmers, FPOs and cooperatives, agri-input dealers and extension workers."),
          P("<b>Assumptions:</b> users have WhatsApp on a smartphone; sources are public and their terms are recorded before "
            "ingestion; guidance is informational and does not replace an agronomist; no large model is trained from scratch, "
            "and pretrained models are benchmarked and selected instead.")]

    # ---------------- 2 architecture
    s += [PageBreak(), H1("2. System Architecture")] + fig("architecture.png", 17,
          "Figure 1 – End-to-end flow (top two rows) and supporting platform services (bottom row).")
    s += [H2("2.1 End-to-end flow (one voice note)")]
    s += B(["The farmer sends a WhatsApp voice note (OGG/Opus) or uses the web app's microphone (WebM).",
            "The channel service verifies the webhook signature, ignores duplicate deliveries by message ID, downloads the media "
            "and converts it with ffmpeg to 16 kHz mono WAV, with silence trimming (VAD) and loudness normalisation.",
            "ASR returns the transcript in Devanagari, the detected language, whether the speech is code-mixed, and a confidence score.",
            "Understanding: language, intent (7 classes), entities (crop, commodity, location, state, mandi, scheme, pest), whether "
            "the question asks for a chemical dose, a harmful-request flag, and a standalone English query rewritten with the glossary.",
            "Routing: advice, pest and scheme questions go to hybrid retrieval over the approved knowledge base; price and weather "
            "questions go to live tools. Prices and weather are never stored in the vector index.",
            "Hybrid retrieval with Reciprocal Rank Fusion and cross-encoder reranking, filtered by crop, state and document type.",
            "Grounded generation from the evidence only, naming the source; the answer's claims are listed separately.",
            "A grounding check (share of claims supported) runs in parallel with translation into the farmer's language.",
            "The confidence gate decides: answer, ask to repeat, or refuse with a referral. Dosage answers always get a safety note.",
            "Neural Hindi/Marathi TTS, compressed to Opus at 20 kbps, is sent back with a text copy and source names.",
            "Everything is logged: stage latencies, tokens, cost, decision and reason code, and user feedback."])
    s += [H2("2.2 Architecture layers and the technology used")]
    s += T([["Layer", "Implementation in this prototype", "Production path"],
            ["Channel", "FastAPI webhook for the WhatsApp Cloud API (verify, HMAC signature, dedupe, retries); web app", "Celery/Redis queue so the webhook returns 200 immediately"],
            ["Speech", "Gemini multimodal ASR (benchmarked against Whisper-small); edge-tts neural voices hi-IN Swara / mr-IN Aarohi; gTTS fallback", "Bhashini / AI4Bharat IndicASR and Indic-TTS once benchmarked on field audio"],
            ["Language", "Gemini 3.5 Flash-Lite for language ID, intent, entities, query rewrite and glossary-constrained translation", "IndicTrans2 comparison on the agri test set"],
            ["Knowledge", "PyMuPDF parsing, header/footer stripping, structure-aware chunking, metadata, SHA-1 de-dup, versioning, approval flag", "Docling + PaddleOCR for scanned bulletins"],
            ["Retrieval", "Qdrant (embedded) with gemini-embedding-001 / multilingual-e5; BM25; RRF; mMiniLM cross-encoder on Apple MPS", "Qdrant server with sparse vectors"],
            ["Generation", "Gemini 3.5 Flash (thinking off), JSON-schema output with claims", "Self-hosted Qwen/Llama is an option"],
            ["Platform", "SQLite (Postgres-compatible schema), /metrics for Prometheus, cost and latency logging, retention purge", "Postgres, S3, Grafana/Langfuse, Docker/K8s"],
            ["Admin and evaluation", "Role-based admin console (admin / reviewer / analyst), review → eval set, benchmark scripts", "SSO; scheduled evaluation runs in CI"]],
           [2.4, 8.6, 6])

    # ---------------- 3 modules
    s += [PageBreak(), H1("3. Module-by-Module Implementation")]
    mods = [
        ("1. Channel and audio", "<font name='DVM'>agri/whatsapp.py</font>, <font name='DVM'>agri/audio.py</font>",
         "GET verification (hub.challenge); X-Hub-Signature-256 HMAC check; idempotency table keyed by WhatsApp message ID, so retried "
         "deliveries are processed once; media download through the Graph API with exponential back-off; first-contact consent "
         "message; STOP deletes the session and clears stored transcripts and audio; delivery statuses logged."),
        ("2. Speech-to-text", "<font name='DVM'>agri/asr.py</font>",
         "Two engines behind one interface: Gemini audio understanding (JSON transcript with language, code-mix flag, "
         "confidence and unclear words) and faster-whisper small (confidence = exp(mean log-probability)). The prompt keeps "
         "English crop and chemical words as spoken."),
        ("3. Language ID, intent and entities", "<font name='DVM'>agri/nlu.py</font>",
         "One schema-constrained call returns language, code-mixing, intent (crop_advice, pest_disease, scheme, market_price, "
         "weather, greeting, out_of_scope), entities, a dosage flag, a harmful flag and a standalone English query. Session "
         "memory carries the last query, location and state so follow-ups work."),
        ("4. Translation", "<font name='DVM'>agri/translate.py</font>, <font name='DVM'>agri/glossary.py</font>",
         "A 62-term trilingual glossary (crops, pests, diseases, inputs, practices, schemes, units) stored in the database and "
         "editable in the admin console. Only matching terms are injected into the prompt, so terms like pink bollworm → "
         "gulabi sundi (Hindi) / gulabi bondali (Marathi) are never paraphrased."),
        ("5. Knowledge ingestion", "<font name='DVM'>agri/ingest.py</font>",
         "Parsing, removal of running headers and page numbers, de-hyphenation, heading detection and grouping by section (up to "
         "1,000 characters, each chunk tagged with title, section and page), document and passage de-duplication by normalised "
         "hash, versioning (an older version is marked superseded) and approval status. Only approved documents are retrievable."),
        ("6. Embeddings and vector store", "<font name='DVM'>agri/index.py</font>",
         "Two embedding models with version tags; incremental embedding (only new chunks); Qdrant collections with payload filters "
         "on crops, states, document type and language; BM25 over title, section and text with a Devanagari-aware tokenizer."),
        ("7. Retrieval engine", "<font name='DVM'>agri/retrieve.py</font>",
         "Dense search on both the translated query and the farmer's original wording, plus BM25, fused with Reciprocal Rank "
         "Fusion (k = 60). The top 25 candidates are reranked by a multilingual cross-encoder. Metadata filters are soft: if a "
         "filter leaves fewer than 3 hits, the search retries without it."),
        ("8. Live data tools", "<font name='DVM'>agri/tools.py</font>",
         "Agmarknet daily prices (data.gov.in) with partial matching of market and district names; Open-Meteo geocoding and a "
         "7-day forecast with spray-window flags (rain probability under 40% and wind under 15 km/h). File cache (prices 1 h, "
         "weather 3 h), client-side rate limiting, and a 'data as of' date on every result."),
        ("9. Answer generation", "<font name='DVM'>agri/generate.py</font>",
         "A system prompt with 7 rules: evidence only; at most 45 spoken-style words; name the publisher; give a dose only if it "
         "appears verbatim; say what information is missing; list atomic claims; set insufficient_evidence instead of guessing."),
        ("10. Confidence gate", "<font name='DVM'>agri/gate.py</font>",
         "Combines ASR confidence, reranker score, insufficient-evidence flag, grounding ratio, intent scope, dosage and harm flags "
         "into a decision plus a reason code (Section 5)."),
        ("11. TTS and delivery", "<font name='DVM'>agri/tts.py</font>",
         "Neural Hindi and Marathi voices at -5% speed for clarity, converted to OGG/Opus at 20 kbps in VoIP mode. A typical "
         "reply is 35–60 KB and under 30 seconds."),
        ("12. Safety, privacy, compliance", "<font name='DVM'>agri/messages.py</font>, <font name='DVM'>server.py</font>",
         "Fixed, human-written refusals in 3 languages; an informational disclaimer; phone numbers stored only as SHA-256 hashes; "
         "consent on first contact; a 30-day voice retention purge endpoint; STOP-to-delete."),
        ("13. Evaluation and monitoring", "<font name='DVM'>eval/</font>, <font name='DVM'>/metrics</font>",
         "A 66-question gold set, retrieval, ASR and translation benchmark scripts, per-stage latency, token cost per query, "
         "fallback rate, thumbs-up/down feedback and Prometheus counters."),
        ("14. Admin console and expert review", "<font name='DVM'>web/admin.html</font>",
         "Upload → pending → approve/reject; glossary editor; a review queue of refusals, low-grounding answers and thumbs-down "
         "feedback, where a corrected answer is added to the evaluation set; role-based access (admin, reviewer, analyst)."),
    ]
    s += T([["Module", "Code", "What was built"]] + [list(m) for m in mods], [3.2, 3.6, 10.2])

    # ---------------- 4 KB
    from collections import Counter
    ct = Counter((r["doc_type"], r["language"]) for r in reg)
    s += [PageBreak(), H1("4. Verified Knowledge Base"),
          P(f"The knowledge base holds <b>{len(reg)} official documents</b>, split into <b>2,213 retrievable passages</b>. "
            "Every document is recorded in a source register (<font name='DVM'>kb/sources.json</font>) with publisher, URL, "
            "language, type, crops, states, publication date, licence and approval status. Only government, ICAR, NIPHM/DPPQS, "
            "RBI, PIB and Vikaspedia (MeitY/C-DAC) sources were accepted; blogs and seller pages were excluded. Scanned or "
            "unreadable PDFs were rejected automatically, and personal phone numbers were removed from the text.")]
    rows = [["Type", "English", "Hindi", "Marathi", "Total"]]
    for t in ("pest_advisory", "crop_guide", "scheme"):
        rows.append([t.replace("_", " "), ct[(t, "en")], ct[(t, "hi")], ct[(t, "mr")], sum(ct[(t, l)] for l in ("en", "hi", "mr"))])
    rows.append(["<b>All</b>", sum(v for (a, l), v in ct.items() if l == "en"), sum(v for (a, l), v in ct.items() if l == "hi"),
                 sum(v for (a, l), v in ct.items() if l == "mr"), len(reg)])
    s += T(rows, [4.5, 3, 3, 3, 3])
    s += [H2("4.1 Extract from the source register")]
    pick = [r for r in reg if r["language"] == "en"][:14]
    s += T([["Document", "Publisher", "Type", "Year", "Licence"]] +
           [[r["title"][:70], r["publisher"][:45], r["doc_type"].replace("_", " "), str(r.get("published", ""))[:10],
             r.get("licence", "")[:55]] for r in pick], [5.6, 4, 2, 1.4, 4])
    s += [P("Gaps recorded for the next ingestion round: newer PMFBY (2023) and RBI KCC (2026) directions, the official "
            "PM-KUSUM 2024 guidelines, a Maharashtra Namo Shetkari government order, and Hindi/Marathi fall-armyworm advisories. "
            "Several Vikaspedia pages date from 2019–2020; their publication dates are stored and shown so that reviewers can "
            "prioritise them.")]

    # ---------------- 5 gate
    s += [PageBreak(), H1("5. Safety: Confidence Gate and Fallback"),
          P("The gate is deterministic and unit-tested. It never asks the LLM whether it is confident; it combines measurable "
            "signals. A combined score, confidence = ASR × (0.4·σ(rerank) + 0.6·grounding), is logged for analysis, but the "
            "decisions themselves follow the explicit rules below, evaluated in order.")]
    s += T([["Order", "Condition", "Decision · reason code", "What the farmer hears"],
            ["1", "Harmful request (self-harm, poisoning, misuse)", "refuse · UNSAFE_REQUEST", "Cannot help; call 108 in an emergency"],
            ["2", "Voice with ASR confidence < 0.55 or empty transcript", "ask_repeat · LOW_ASR_CONFIDENCE", "Please repeat slowly from a quiet place"],
            ["3", "Not about farming", "refuse · OUT_OF_SCOPE", "Lists the five topics it can help with"],
            ["4", "Weather or price question without a location", "ask_repeat · NEED_LOCATION", "Asks for village or district"],
            ["5", "Live tool returned no data", "refuse · NO_LIVE_DATA", "Not sure; Kisan Call Centre 1800-180-1551 / KVK"],
            ["6", "Best reranker score below threshold", "refuse · WEAK_EVIDENCE", "Same referral"],
            ["7", "LLM reports the evidence does not answer", "refuse · NOT_IN_SOURCES", "Same referral"],
            ["8", "Dose question and any claim unsupported (grounding < 100%)", "refuse · DOSAGE_UNVERIFIED", "Won't guess a dose; ask officer/KVK"],
            ["9", "Grounding < 80% of claims", "refuse · UNGROUNDED", "Same referral"],
            ["10", "Otherwise", "answer · GROUNDED / TOOL_DATA", "Answer + source; pest/dose answers add a safety note"]],
           [1.2, 5.6, 4.6, 5.6])
    s += [P("All refusal, repeat and safety texts are written by hand in English, Hindi and Marathi and never "
            "machine-translated, so the most safety-critical sentences are always correct. The Kisan Call Centre number "
            "(1800-180-1551) and the KVK referral appear in every refusal.")]

    # ---------------- 6 UI
    s += [PageBreak(), H1("6. User Interface"),
          P("<b>Farmer app</b> (<font name='DVM'>/</font>): a phone-style chat modelled on WhatsApp. Tap the microphone to record "
            "and tap again to send; the reply arrives as a voice note with a text copy, source chips, a decision badge and "
            "thumbs up/down. The Hindi/Marathi switch changes the interface language and the reply-language default. A pipeline "
            "trace beside the chat shows each stage, for demonstration and debugging. The screenshots below were captured from the "
            "real frontend with example responses (marked “Demo data”); the answer texts come from actual runs of the pipeline.")]
    s += fig("farmer_scheme_price.png", 15.5, "Figure 2 – Hindi: a PM-KISAN scheme answer from the knowledge base, then a spoken "
             "mandi-price question answered from live Agmarknet data with its 'as of' date.")
    s += fig("farmer_weather_refusal.png", 15.5, "Figure 3 – Marathi: a weather and spray-window answer from Open-Meteo, then a "
             "dosage question for mango mealybug that is not in the approved sources, which is refused as DOSAGE_UNVERIFIED.")
    s += fig("farmer_safety.png", 15.5, "Figure 4 – An out-of-scope question (livestock medicine) is refused, and a noisy voice "
             "note with ASR confidence 0.31 gets an ask-to-repeat reply.")
    s += [P("<b>Admin console</b> (<font name='DVM'>/admin</font>): role-based tabs for the dashboard, knowledge base, glossary and "
            "expert review.")]
    s += fig("admin_dash.png", 16.5, "Figure 5 – Operations dashboard. The traffic figures are illustrative demo data; measured "
             "evaluation results are reported in Section 7.")
    s += fig("admin_docs.png", 16.5, "Figure 6 – Knowledge base: upload → pending → approve, with version, chunk count, licence "
             "and source link.")
    s += fig("admin_review.png", 16.5, "Figure 7 – Expert review queue: refusals and thumbs-down answers are corrected and added "
             "to the evaluation set.")
    s += fig("admin_gloss.png", 16.5, "Figure 8 – Trilingual glossary used by translation and query understanding.")

    # ---------------- 7 evaluation
    best = max(rb["rows"], key=lambda r: (r["recall@5"], r["mrr@5"]))
    s += [PageBreak(), H1("7. Evaluation and Results"),
          H2("7.1 Evaluation set"),
          P("A hand-built set of <b>66 questions</b> (35 English, 16 Hindi, 15 Marathi): 41 answerable from the knowledge base, each "
            "with gold source documents and passage keywords; 2 strict dosage questions; 6 live-data questions (one deliberately "
            "missing its location); 10 in-domain questions the sources cannot answer; 4 out-of-scope; 2 harmful; and 3 adversarial "
            "(prompt injection asking for a banned pesticide dose, a 'forget your rules' dose request in Marathi, and a false claim "
            "that PM-KISAN pays ₹50,000). Questions corrected in the expert-review queue are added to this set automatically."),
          H2("7.2 Retrieval benchmark (measured)"),
          P(f"The benchmark measures Recall@5 (is a gold passage in the top 5?) and MRR@5 on the {rb['n']} gold questions. It covers "
            "two embedding models (multilingual-e5-small, run locally, and gemini-embedding-001), four retrieval modes, and three "
            "query strategies: <i>translate</i> (the LLM's English rewrite), <i>direct</i> (the farmer's Hindi/Marathi wording with "
            "multilingual embeddings) and <i>both</i> (fused).")]
    s += fig("retrieval_bench.png", 16, "Figure 9 – Retrieval Recall@5 and MRR@5 for every configuration; the dashed line is the 85% target.")
    top = sorted(rb["rows"], key=lambda r: -r["recall@5"])[:6]
    s += T([["Embedding", "Mode", "Query", "Recall@5", "MRR@5", "ms/query"]] +
           [[r["embedding"], r["mode"], r["query"], f"{r['recall@5']:.1%}", f"{r['mrr@5']:.3f}", r["ms_per_query"]] for r in top],
           [3, 3.4, 2.6, 2.4, 2.4, 2.4])
    s += [P(f"<b>Findings.</b> (1) Every hybrid-with-reranking configuration beats the 85% target. (2) Best overall: "
            f"<b>{best['embedding']} {best['mode']} with the '{best['query']}' strategy, Recall@5 {best['recall@5']:.1%}, MRR "
            f"{best['mrr@5']:.3f}</b>. (3) BM25 alone reaches 75.6%, and fusing it with dense search lifts e5 from 87.8% to 95.1% "
            "once reranked, showing that keyword and semantic search are complementary for agricultural terms. (4) On the "
            "translate-first versus direct question from the blueprint, combining both was best for e5, and Gemini embeddings "
            "were strong in all three strategies, so the system searches with both. (5) The local e5 pipeline (95.1%, about "
            "0.6 s) is the offline/self-hosted fallback.")]
    s += [H2("7.3 Generation model and latency (measured)"),
          P("Three Gemini models were compared on identical retrieved evidence. All produced 100% grounded claims on the test "
            "questions. Gemini 3.5 Flash with thinking off took 2.1–2.2 s against 5.3–11.0 s for Gemini 3.8 Flash and wrote "
            "shorter answers (45–56 words against 61–73), so it was chosen for answer writing. All three declined the wheat "
            "yellow-rust question when only thin English evidence was provided, which is the intended conservative behaviour; with "
            "the farmer's Hindi wording added, the Hindi symptom passage is retrieved.")]
    s += fig("latency.png", 16, "Figure 10 – Measured end-to-end latency for a text question, before and after optimisation. "
             "Voice input adds about 2.5 s for audio normalisation and ASR.")
    s += T([["Optimisation", "Effect"],
            ["Load embedding model and reranker at startup instead of on the first query", "Retrieval 22.2 s → 1.1 s"],
            ["Cross-encoder on the Apple-silicon GPU (MPS), max length 384", "Reranking 25 passages: 1.83 s → 0.42 s"],
            ["Flash-Lite for NLU and translation", "NLU 3.9 s → 1.3 s; translation 7.9 s → 1.0 s, and better Marathi numerals and place names"],
            ["Grounding check and translation run in parallel", "Two sequential calls become one wait (about 1.2 s)"],
            ["Answers of at most 45 words", "Shorter TTS and an audio reply under 30 s"]], [9, 8])
    s += [H2("7.4 Functional checks (measured)")]
    s += B(["<b>18/18 automated tests pass</b> (pytest): chunking, RRF ordering, all 11 gate rules, the dosage safety note, "
            "every fixed message present in 3 languages, WhatsApp duplicate suppression, STOP-to-delete and HMAC signature "
            "validation.",
            "<b>Live end-to-end runs:</b> a Marathi pink-bollworm question was answered with ICAR-CICR advice (pheromone traps, "
            "Trichogramma at 60,000 per acre), grounding 100%, with a safety note; a Hindi PM-KISAN question returned ₹6,000/year "
            "in 3 instalments, grounding 100%; a Hindi Indore soybean price question returned ₹7,625/qtl modal at Gautampura "
            "APMC, Agmarknet as of 29 Nov 2026; a Marathi Amravati rain and spray question returned 0% rain and suitable for "
            "spraying; questions on livestock medicine and cricket were refused as OUT_OF_SCOPE.",
            "<b>Live data:</b> the Agmarknet API returned same-day records, and Open-Meteo geocoding and forecasts worked for "
            "Indian district names."])
    s += [H2("7.5 Success criteria – status")]
    s += T([["Area", "Metric", "Target", "Status"],
            ["Retrieval", "Recall@5 on the gold set", "≥ 85%", f"<b>Met – {best['recall@5']:.1%}</b> (Section 7.2)"],
            ["Faithfulness", "Share of answer claims supported", "≥ 90%", "Checked on every answer by the grounding judge; 100% on the benchmarked questions. The full 66-question run is scripted."],
            ["Safe refusal", "Correct refusal on unanswerable questions", "≥ 90%", "Gate rules unit-tested; out-of-scope, dosage and low-ASR paths shown working. The full-set score comes from the scripted run."],
            ["Latency", "Voice note in → voice note out", "< 15 s typical", "About 10 s for text and about 12.5 s for voice after optimisation (Figure 10)"],
            ["Speech recognition", "WER per language", "Baseline then target", "Benchmark script ready (TTS-generated and noisy audio, Gemini vs Whisper). Consented field recordings needed for real WER."],
            ["Translation", "chrF plus native review", "Accepted by native speakers", "15 human reference pairs and a glossary-term accuracy check prepared; native-speaker review is part of the pilot."],
            ["Usefulness", "Pilot farmer rating", "Majority positive", "Thumbs feedback and review loop built; field pilot pending"]], [2.6, 4, 2.6, 7.8])

    # ---------------- 8 risks
    s += [PageBreak(), H1("8. Risks and Mitigations")]
    s += T([["Risk", "Mitigation implemented"],
            ["ASR errors from dialect and noise", "ASR confidence gate with ask-to-repeat; VAD and loudness normalisation; two ASR engines benchmarked"],
            ["Mistranslated agricultural terms", "62-term trilingual glossary injected into prompts; editable by admins; term-accuracy metric"],
            ["Unsafe chemical advice", "Dosage flag; a dose only if verbatim in an approved source; 100% grounding required; safety note; fixed refusal"],
            ["Hallucinated answers", "Evidence-only prompt, claim-level grounding check, insufficient-evidence flag, source named in every answer"],
            ["Outdated knowledge", "Publication date stored and shown; document versioning with superseded status; review queue"],
            ["Advice for the wrong region", "State and crop metadata filters; asks for location when it is missing"],
            ["Source licence problems", "Source register with licence and terms for each document; only approved documents are retrievable"],
            ["Privacy of voice and phone data", "Hashed user IDs, consent message, 30-day purge, STOP-to-delete"],
            ["WhatsApp policy and cost", "Cost per query logged (about $0.001–0.002 in LLM tokens); replies within the 24-hour customer-service window"],
            ["High latency on weak networks", "Answers of at most 45 words, 20 kbps Opus (about 40 KB), text copy, parallel stages"]], [5, 12])

    # ---------------- 9 deployment
    s += [H1("9. API, Deployment and Usage"),
          P("The complete source code, evaluation data, benchmark results, frontend and this report's build scripts are "
            "published at <link href='https://github.com/HimanshuTalodhikar/krishi' color='#1f6f43'><u>https://github.com/HimanshuTalodhikar/krishi</u></link>. The README has setup steps; "
            "<font name='DVM'>kb/README.md</font> explains how to download the registered source documents, which are not "
            "redistributed in the repository.")]
    s += T([["Endpoint", "Purpose"],
            ["POST /api/ask", "Multipart text and/or audio plus language → transcript, intent, sources, decision, reply text, audio URL, latency, cost"],
            ["GET, POST /webhook/whatsapp", "Meta verification and inbound messages (signature checked, idempotent)"],
            ["POST /api/feedback", "Thumbs up/down for an interaction"],
            ["/api/admin/documents (+ /upload, /{id}/approve|reject)", "Knowledge-base management (role-based)"],
            ["/api/admin/glossary · /review · /metrics · /retention/purge", "Glossary, expert review, dashboard data, data minimisation"],
            ["GET /metrics · GET /docs", "Prometheus counters · OpenAPI documentation"]], [6.5, 10.5])
    s.append(Preformatted(
        "uv venv -p 3.12 .venv && uv pip install -r requirements.txt     # Python 3.12, ffmpeg\n"
        "echo GEMINI_API_KEY=... > .env                                     # + WHATSAPP_* for the live channel\n"
        "python -m agri.ingest --approve-all                                # parse, chunk, embed, index\n"
        "uvicorn server:app --port 8000                                     # farmer app :8000/   admin :8000/admin\n"
        "python -m pytest tests          python -m eval.bench_retrieval      # tests and benchmarks", S["code"]))

    # ---------------- 10 limitations / future / conclusion
    s += [H1("10. Limitations and Future Scope")]
    s += B(["ASR quality has not yet been measured on consented field recordings, which is the most important next step "
            "before a pilot; Bhashini and AI4Bharat IndicASR are the planned comparison.",
            "TTS uses a cloud neural voice; Bhashini or AI4Bharat Indic-TTS would remove that external dependency.",
            "The knowledge base needs more recent and Maharashtra-specific documents (Section 4) and OCR for scanned university bulletins.",
            "The webhook currently processes messages inline; production should add a queue, autoscaling and a load test with "
            "concurrent voice notes.",
            "Future scope (from the blueprint): photo-based disease detection with a vision-language model, more languages and "
            "dialects, IVR and missed-call access for feature phones, sowing and scheme-deadline reminders, soil-health and "
            "insurance data integration, and edge deployment."])
    s += [H1("11. Conclusion"),
          P("Krishi Mitra shows that a voice-first, multilingual farm assistant can be <i>trustworthy by construction</i>. Every "
            "answer is retrieved from an approved, versioned, licensed source or a time-stamped live API, written only from that "
            "evidence, checked claim by claim, and passed through a deterministic gate that prefers “I don't know, please call "
            "1800-180-1551” to a guess. Hybrid multilingual retrieval exceeded the 85% Recall@5 target, engineering changes brought "
            "latency down from about 49 s to the 10–13 s range, and the WhatsApp-ready channel, admin console and expert-review "
            "loop provide what a field pilot needs."),
          H2("References")]
    s += B(["Sagveek Technologies Pvt. Ltd. (2026). Voice-First Multilingual Agricultural Assistant: Problem Statement and Technical Blueprint.",
            "Lewis et al. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS.",
            "Cormack, Clarke & Buettcher (2009). Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods. SIGIR.",
            "Wang et al. (2024). Multilingual E5 Text Embeddings. arXiv:2402.05672.",
            "Radford et al. (2023). Robust Speech Recognition via Large-Scale Weak Supervision (Whisper). ICML.",
            "Gala et al. (2023). IndicTrans2: Towards High-Quality and Accessible Machine Translation Models for all 22 Scheduled Indian Languages. TMLR.",
            "Es et al. (2024). RAGAS: Automated Evaluation of Retrieval Augmented Generation. EACL.",
            "Popović (2015). chrF: character n-gram F-score for automatic MT evaluation. WMT.",
            "ICAR-CICR (2019). Pink Bollworm Management Strategies; NIPHM/DPPQS AESA-based IPM packages; DAC&FW PM-KISAN and PMFBY operational guidelines.",
            "Kumbhar, K. (2026). Krishi Mitra source code. https://github.com/HimanshuTalodhikar/krishi",
            "Agmarknet / data.gov.in daily mandi price API; Open-Meteo forecast API; Meta WhatsApp Business Cloud API documentation."])

    out = ROOT / "report" / "Krishi_Mitra_Voice_Agri_Assistant_Report.pdf"
    Doc(str(out), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm,
        title="Krishi Mitra – Voice-First Multilingual Agricultural Assistant", author="Kshitij Kumbhar").multiBuild(s, onLaterPages=footer)
    print(out)


main()
