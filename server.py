"""FastAPI backend.   .venv/bin/uvicorn server:app --port 8000
  /            farmer web app (voice/text chat)          /admin   admin console
  /docs        OpenAPI documentation                      /metrics Prometheus metrics
"""
import json
import statistics
from contextlib import asynccontextmanager
import time
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from agri import db, glossary, ingest, pipeline, whatsapp
from agri.config import AUDIO_DIR, EVAL_DIR, RAW_DIR, ROLE_TOKENS, VOICE_RETENTION_DAYS, WA_VERIFY_TOKEN
from agri.index import Index, build

WEB = Path(__file__).parent / "web"


@asynccontextmanager
async def lifespan(_app):
    """Load glossary, vector index, embedding model and reranker once, before the first farmer query."""
    from agri.retrieve import _reranker
    glossary.terms(); Index.get(); _reranker()
    yield


app = FastAPI(title="Krishi Mitra – Voice-First Agri Assistant API", version="1.0", lifespan=lifespan)


# ------------------------------------------------------------------ farmer channel
@app.get("/", response_class=HTMLResponse)
def farmer_ui():
    return (WEB / "farmer.html").read_text()


@app.get("/admin", response_class=HTMLResponse)
def admin_ui():
    return (WEB / "admin.html").read_text()


@app.get("/audio/{name}")
def get_audio(name: str):
    p = AUDIO_DIR / Path(name).name
    if not p.exists(): raise HTTPException(404)
    return FileResponse(p, media_type="audio/ogg")


@app.post("/api/ask")
async def ask(text: str | None = Form(None), lang: str | None = Form(None), user: str = Form("web-demo"),
              audio: UploadFile | None = File(None)):
    data = await audio.read() if audio else None
    if not data and not (text and text.strip()):
        raise HTTPException(422, "send text or audio")
    # the pipeline is blocking (model inference, HTTP calls, asyncio.run for TTS): run it off the event loop
    res = await run_in_threadpool(pipeline.run, text=text, audio_bytes=data, lang_pref=lang, user=user, channel="web")
    return res


class Feedback(BaseModel):
    id: int
    value: int   # +1 / -1


@app.post("/api/feedback")
def feedback(f: Feedback):
    db.x("UPDATE interactions SET feedback=? WHERE id=?", (f.value, f.id)); return {"ok": True}


@app.get("/api/health")
def health():
    return {"status": "ok", "chunks_indexed": len(Index.get().rows), "embedding_models": Index.get().models}


# ------------------------------------------------------------------ WhatsApp webhook
@app.get("/webhook/whatsapp", response_class=PlainTextResponse)
def wa_verify(mode: str = Query(None, alias="hub.mode"), token: str = Query(None, alias="hub.verify_token"),
              challenge: str = Query(None, alias="hub.challenge")):
    if mode == "subscribe" and token == WA_VERIFY_TOKEN:
        return challenge
    raise HTTPException(403)


@app.post("/webhook/whatsapp")
async def wa_inbound(request: Request, x_hub_signature_256: str | None = Header(None)):
    body = await request.body()
    if not whatsapp.valid_signature(body, x_hub_signature_256):
        raise HTTPException(401)
    # Production: enqueue to Celery/Redis and return 200 immediately (WhatsApp retries after ~20 s).
    tr = whatsapp.transport()
    results = await run_in_threadpool(whatsapp.handle, json.loads(body), tr, pipeline.run)
    return {"results": results, **({"dry_run_sent": tr.sent} if isinstance(tr, whatsapp.DryRun) else {})}


# ------------------------------------------------------------------ admin (role-based)
LEVEL = {"analyst": 1, "reviewer": 2, "admin": 3}


def role(min_role: str):
    def dep(authorization: str = Header("")):
        r = ROLE_TOKENS.get(authorization.removeprefix("Bearer ").strip())
        if not r or LEVEL[r] < LEVEL[min_role]:
            raise HTTPException(403, f"requires {min_role}")
        return r
    return dep


@app.get("/api/admin/whoami")
def whoami(r=Depends(role("analyst"))):
    return {"role": r}


@app.get("/api/admin/documents")
def documents(r=Depends(role("analyst"))):
    return db.q("SELECT id,file,title,publisher,language,doc_type,crops,states,published,licence,version,status,"
                "approved_by,n_chunks,url FROM documents ORDER BY status, doc_type, title")


@app.post("/api/admin/documents/upload")
async def upload(file: UploadFile = File(...), title: str = Form(...), publisher: str = Form(...),
                 url: str = Form(""), language: str = Form("en"), doc_type: str = Form("crop_guide"),
                 crops: str = Form(""), states: str = Form("All India"), published: str = Form("unknown"),
                 licence: str = Form(...), r=Depends(role("admin"))):
    name = Path(file.filename).name
    if Path(name).suffix.lower() not in (".pdf", ".txt"):
        raise HTTPException(422, "pdf or txt only")
    (RAW_DIR / name).write_bytes(await file.read())
    meta = {"file": name, "title": title, "publisher": publisher, "url": url, "language": language,
            "doc_type": doc_type, "crops": [c for c in crops.split(",") if c.strip()],
            "states": [s for s in states.split(",") if s.strip()], "published": published, "licence": licence}
    return {"result": ingest.ingest_one(meta), "status": "pending – approve to make it retrievable"}


@app.post("/api/admin/documents/{doc_id}/{action}")
def doc_action(doc_id: int, action: str, r=Depends(role("reviewer"))):
    if action not in ("approve", "reject"): raise HTTPException(404)
    db.x("UPDATE documents SET status=?, approved_by=? WHERE id=?",
         ("approved" if action == "approve" else "rejected", r, doc_id))
    build(("e5",)); return {"ok": True}


@app.get("/api/admin/glossary")
def gl_list(r=Depends(role("analyst"))):
    return glossary.terms()


class Term(BaseModel):
    en: str; hi: str; mr: str; type: str = ""


@app.post("/api/admin/glossary")
def gl_add(t: Term, r=Depends(role("admin"))):
    db.glossary_upsert(t.en, t.hi, t.mr, t.type); return {"ok": True}


@app.get("/api/admin/review")
def review_queue(r=Depends(role("reviewer")), include_reviewed: bool = False):
    rows = db.q(f"""SELECT *, CASE WHEN json_extract(scores,'$.grounding') < 0.9 THEN 1 ELSE 0 END confidence_low
                    FROM interactions ORDER BY ts DESC LIMIT 300""")
    rows = [x for x in rows if (x["decision"] != "answer" or x["confidence_low"] or x["feedback"] == -1)
            and (include_reviewed or not x["reviewed"])]
    return rows[:100]


class Review(BaseModel):
    corrected_answer: str = ""
    add_to_eval: bool = True
    answerable: bool = True
    source_doc: str = ""


@app.post("/api/admin/review/{iid}")
def review(iid: int, rv: Review, r=Depends(role("reviewer"))):
    it = db.q("SELECT * FROM interactions WHERE id=?", (iid,), one=True)
    if not it: raise HTTPException(404)
    db.x("UPDATE interactions SET reviewed=1, corrected_answer=? WHERE id=?", (rv.corrected_answer, iid))
    if rv.add_to_eval and it["transcript"]:
        db.x("INSERT INTO eval_cases(question,lang,expected,source_doc,answerable,added_by,ts) VALUES(?,?,?,?,?,?,?)",
             (it["transcript"], it["lang"], rv.corrected_answer, rv.source_doc, int(rv.answerable), r, time.time()))
    return {"ok": True}


@app.get("/api/admin/metrics")
def metrics_json(r=Depends(role("analyst"))):
    rows = db.q("SELECT * FROM interactions")
    lat = [json.loads(x["latency"] or "{}").get("total") for x in rows]
    lat = sorted(l for l in lat if l)
    by = lambda k: {v: sum(1 for x in rows if x[k] == v) for v in sorted({x[k] for x in rows if x[k]})}
    ev = EVAL_DIR / "results.json"
    return {
        "queries": len(rows), "fallback_rate": round(sum(x["decision"] != "answer" for x in rows) / len(rows), 3) if rows else 0,
        "latency_p50": round(statistics.median(lat), 2) if lat else None,
        "latency_p90": round(lat[int(0.9 * (len(lat) - 1))], 2) if lat else None,
        "cost_per_query_usd": round(sum(x["cost"] or 0 for x in rows) / len(rows), 5) if rows else 0,
        "feedback_up": sum(1 for x in rows if x["feedback"] == 1), "feedback_down": sum(1 for x in rows if x["feedback"] == -1),
        "by_intent": by("intent"), "by_lang": by("lang"), "by_reason": by("reason"), "by_channel": by("channel"),
        "documents": by_status(), "eval": json.loads(ev.read_text()) if ev.exists() else None,
        "recent": db.q("SELECT id,ts,channel,lang,intent,decision,reason,transcript,answer_local,feedback FROM "
                       "interactions ORDER BY ts DESC LIMIT 15")}


def by_status():
    return {r["status"]: r["n"] for r in db.q("SELECT status, COUNT(*) n FROM documents GROUP BY status")}


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus():
    rows = db.q("SELECT decision, reason, latency, cost FROM interactions")
    lines = ["# TYPE agri_queries_total counter"]
    for (d, rs), n in _count((x["decision"], x["reason"]) for x in rows).items():
        lines.append(f'agri_queries_total{{decision="{d}",reason="{rs}"}} {n}')
    tot = [json.loads(x["latency"] or "{}").get("total", 0) for x in rows]
    lines += ["# TYPE agri_latency_seconds_sum counter", f"agri_latency_seconds_sum {sum(tot):.2f}",
              f"agri_latency_seconds_count {len(tot)}", "# TYPE agri_cost_usd_total counter",
              f"agri_cost_usd_total {sum(x['cost'] or 0 for x in rows):.5f}"]
    return "\n".join(lines) + "\n"


def _count(it):
    c = {}
    for k in it: c[k] = c.get(k, 0) + 1
    return c


@app.post("/api/admin/retention/purge")
def purge(r=Depends(role("admin"))):
    """Data-minimisation job (run daily via cron): delete reply/voice audio older than the retention window."""
    cutoff = time.time() - VOICE_RETENTION_DAYS * 86400; n = 0
    for p in AUDIO_DIR.glob("*.ogg"):
        if p.stat().st_mtime < cutoff: p.unlink(); n += 1
    db.x("UPDATE interactions SET audio_path=NULL WHERE ts<?", (cutoff,))
    return {"deleted_files": n}
