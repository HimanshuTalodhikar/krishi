"""End-to-end orchestration (spec §3.1): audio -> ASR -> NLU -> retrieval/tools -> generation -> grounding ->
confidence gate -> translation -> TTS -> log."""
import hashlib
from concurrent.futures import ThreadPoolExecutor
import time
import uuid

from . import audio, asr, db, generate, llm, nlu, tools, translate, tts
from .config import ASR_MIN_CONF, AUDIO_DIR
from .gate import Signals, decide
from .messages import REFUSAL_MSG, msg
from .retrieve import retrieve


def user_hash(uid: str) -> str:
    return hashlib.sha256(uid.encode()).hexdigest()[:16]     # phone numbers are never stored in clear


def lang_hint(u, res, lang_pref, sess):
    l = u.language if u and u.language in ("hi", "mr", "en") else None
    l = l or (res.get("asr", {}).get("language") if res.get("asr", {}).get("language") in ("hi", "mr", "en") else None)
    l = l or lang_pref or sess.get("lang") or "hi"
    if lang_pref in ("hi", "mr") and l == "en" and res.get("input_type") == "voice":
        l = lang_pref
    return l


_pool = ThreadPoolExecutor(4)


def _ground_and_translate(ans, evidence, lang):
    """Grounding check and answer translation are independent, so they run concurrently."""
    g = _pool.submit(generate.check_grounding, ans.claims, evidence)
    tr = _pool.submit(translate.translate, ans.answer, "en", lang) if lang != "en" else None
    score, verdicts = g.result()
    return score, verdicts, (tr.result() if tr else ans.answer)


def run(text: str | None = None, audio_bytes: bytes | None = None, lang_pref: str | None = None,
        user: str = "web-demo", channel: str = "web", speak: bool = True, asr_engine: str = "gemini",
        log: bool = True) -> dict:
    t0 = time.time(); lat = {}; tok0 = (llm.USAGE["in"], llm.USAGE["out"])
    uh = user_hash(user); sess = db.session(uh) or {}
    sig = Signals(input_type="voice" if audio_bytes else "text")
    res = {"id": None, "input_type": sig.input_type, "transcript": text, "sources": [], "tool": None}

    # 1-2. audio + ASR
    if audio_bytes:
        t = time.time(); wav = audio.normalize(audio_bytes); lat["audio"] = time.time() - t
        t = time.time(); a = asr.transcribe(wav, asr_engine); lat["asr"] = time.time() - t
        text = a["transcript"]; sig.asr_conf = a["confidence"]; sig.transcript_empty = not text.strip()
        res.update(transcript=text, asr=a)
    # 3. understanding
    u = None
    if text and text.strip():
        t = time.time(); u = nlu.understand(text, sess.get("last_query") or ""); lat["nlu"] = time.time() - t
        sig.intent, sig.harmful, sig.dosage = u.intent, u.harmful_or_unsafe, u.asks_chemical_dosage
        e = u.entities
        res["understanding"] = u.model_dump()
    lang = lang_hint(u, res, lang_pref, sess)
    ans = None; pre = None
    proceed = u and not sig.harmful and not (sig.input_type == "voice" and sig.asr_conf < ASR_MIN_CONF)
    if proceed and u.intent in ("crop_advice", "pest_disease", "scheme"):
        t = time.time()
        state = e.state or sess.get("state")
        passages = retrieve(u.standalone_query_en, text, u.intent, e.crop, state)
        lat["retrieval"] = time.time() - t
        sig.top_rerank = passages[0]["rerank"] if passages else None
        if passages:
            t = time.time(); ans = generate.answer_from_passages(u.standalone_query_en, passages, sig.dosage)
            lat["generation"] = time.time() - t
            sig.insufficient = ans.insufficient_evidence
            if not ans.insufficient_evidence:
                t = time.time()
                sig.grounding, res["grounding_verdicts"], pre = _ground_and_translate(
                    ans, generate.evidence_block(passages), lang_hint(u, res, lang_pref, sess))
                lat["grounding+translation"] = time.time() - t
            used = [passages[i - 1] for i in (ans.evidence_used or []) if 0 < i <= len(passages)] or passages[:2]
            res["sources"] = [{"title": p["title"], "publisher": p["publisher"], "url": p["url"],
                               "section": p["section"], "published": p["published"], "rerank": p.get("rerank"),
                               "doc_type": p["doc_type"], "snippet": p["text"][:300]} for p in used]
        res["evidence"] = generate.evidence_block(passages)
        res["retrieved"] = [{"chunk_id": p["chunk_id"], "title": p["title"], "file": p["file"], "rerank": p.get("rerank"),
                             "text": p["text"][:400]}
                            for p in passages]
    elif proceed and u.intent in ("market_price", "weather"):
        t = time.time()
        place = e.location or e.mandi or sess.get("location")
        state = e.state or sess.get("state")
        try:
            if u.intent == "weather":
                if not place:
                    sig.need_location = True; data = None
                else:
                    data = tools.weather(place)
            else:
                if not e.commodity and not e.crop:
                    data = None
                else:
                    data = tools.mandi_prices(e.commodity or e.crop, state, None, e.mandi)
            sig.tool_ok = bool(data) and not data.get("error") and bool(data.get("records", data.get("days")))
        except Exception as ex:
            data, sig.tool_ok = {"error": f"{type(ex).__name__}: {ex}"}, False
        lat["tool"] = time.time() - t
        res["tool"] = {"name": u.intent, "data": data}
        if sig.tool_ok:
            t = time.time(); ans = generate.answer_from_tool(u.standalone_query_en, u.intent, data)
            lat["generation"] = time.time() - t
            sig.insufficient = ans.insufficient_evidence
            if not ans.insufficient_evidence:
                t = time.time()
                sig.grounding, res["grounding_verdicts"], pre = _ground_and_translate(
                    ans, str(data), lang_hint(u, res, lang_pref, sess))
                lat["grounding+translation"] = time.time() - t
            else:
                sig.grounding = 0.0
            res["evidence"] = str(data)
            res["sources"] = [{"title": data["source"], "publisher": data["source"], "data_as_of": data["data_as_of"]}]
    # 4. gate
    d = decide(sig)
    if d.action == "answer" and d.reason != "GREETING":
        reply = pre if pre is not None else (translate.translate(ans.answer, "en", lang) if lang != "en" else ans.answer)
        if d.safety_note:
            reply += " " + msg("SAFETY_NOTE", lang)
        answer_en = ans.answer
    else:
        reply = msg(REFUSAL_MSG.get(d.reason, "NOT_SURE"), lang); answer_en = msg(REFUSAL_MSG.get(d.reason, "NOT_SURE"), "en")
    # 5. TTS
    audio_path = None
    if speak:
        t = time.time()
        try:
            ogg, eng = tts.synthesize(reply, lang)
            audio_path = AUDIO_DIR / f"{uuid.uuid4().hex}.ogg"; audio_path.write_bytes(ogg)
            res["tts_engine"] = eng; res["audio_bytes"] = len(ogg)
        except Exception as ex:
            res["tts_error"] = str(ex)
        lat["tts"] = time.time() - t
    lat["total"] = time.time() - t0
    tin, tout = llm.USAGE["in"] - tok0[0], llm.USAGE["out"] - tok0[1]
    res.update(lang=lang, decision=d.action, reason=d.reason, confidence=d.confidence, reply=reply,
               answer_en=answer_en, latency={k: round(v, 2) for k, v in lat.items()},
               signals={"asr_conf": sig.asr_conf, "top_rerank": sig.top_rerank, "grounding": sig.grounding,
                        "dosage": sig.dosage, "intent": sig.intent,
                        **({"tool_error": data.get("error")} if res.get("tool") and isinstance(data, dict) and data.get("error") else {})},
               tokens={"in": tin, "out": tout}, cost_usd=round(llm.cost_usd(tin, tout), 5),
               audio_url=f"/audio/{audio_path.name}" if audio_path else None)
    # 6. session + log
    if u:
        db.session_update(uh, lang=lang, location=(u.entities.location or None), state=(u.entities.state or None),
                          last_query=u.standalone_query_en)
    if log:
        res["id"] = db.log_interaction({
            "ts": time.time(), "channel": channel, "user_hash": uh, "lang": lang, "input_type": sig.input_type,
            "transcript": text, "asr_conf": sig.asr_conf, "intent": sig.intent,
            "entities": u.entities.model_dump() if u else {}, "query_en": u.standalone_query_en if u else None,
            "decision": d.action, "reason": d.reason, "answer_en": answer_en, "answer_local": reply,
            "sources": res["sources"], "scores": res["signals"], "latency": res["latency"],
            "tokens_in": tin, "tokens_out": tout, "cost": res["cost_usd"],
            "audio_path": str(audio_path) if audio_path else None})
    return res
