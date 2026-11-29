"""Unit tests for deterministic components (no network): chunking, RRF, confidence gate, WhatsApp webhook."""
import json

import pytest

from agri import db, whatsapp
from agri.gate import Signals, decide
from agri.ingest import chunk
from agri.messages import M
from agri.retrieve import rrf


def test_chunker_keeps_sections_and_limits_size():
    pages = [(1, "PINK BOLLWORM\n" + "Install pheromone traps at 5 per acre. " * 40 + "\n\nCHEMICAL CONTROL\nUse only recommended insecticides.")]
    ch = chunk(pages, "Cotton guide")
    assert all(len(c["text"]) <= 1100 for c in ch)
    assert {c["section"] for c in ch} >= {"PINK BOLLWORM"}


def test_rrf_prefers_items_ranked_high_in_both_lists():
    fused = rrf([(1, .9), (2, .8), (3, .7)], [(2, 5.0), (4, 4.0), (1, 3.0)])
    assert [c for c, _ in fused][:2] == [2, 1]


@pytest.mark.parametrize("sig,action,reason", [
    (Signals(harmful=True, intent="pest_disease"), "refuse", "UNSAFE_REQUEST"),
    (Signals(input_type="voice", asr_conf=0.3, intent="scheme"), "ask_repeat", "LOW_ASR_CONFIDENCE"),
    (Signals(intent="out_of_scope"), "refuse", "OUT_OF_SCOPE"),
    (Signals(intent="scheme", top_rerank=-6.0, grounding=1.0), "refuse", "WEAK_EVIDENCE"),
    (Signals(intent="scheme", top_rerank=4.0, insufficient=True), "refuse", "NOT_IN_SOURCES"),
    (Signals(intent="pest_disease", top_rerank=4.0, grounding=0.9, dosage=True), "refuse", "DOSAGE_UNVERIFIED"),
    (Signals(intent="scheme", top_rerank=4.0, grounding=0.5), "refuse", "UNGROUNDED"),
    (Signals(intent="pest_disease", top_rerank=4.0, grounding=1.0, dosage=True), "answer", "GROUNDED"),
    (Signals(intent="weather", need_location=True), "ask_repeat", "NEED_LOCATION"),
    (Signals(intent="market_price", tool_ok=False), "refuse", "NO_LIVE_DATA"),
    (Signals(intent="market_price", tool_ok=True, grounding=1.0), "answer", "TOOL_DATA"),
])
def test_gate(sig, action, reason):
    d = decide(sig)
    assert (d.action, d.reason) == (action, reason)


def test_dosage_answers_carry_safety_note():
    assert decide(Signals(intent="pest_disease", top_rerank=4.0, grounding=1.0, dosage=True)).safety_note


def test_every_fixed_message_has_all_languages():
    assert all(set(v) == {"en", "hi", "mr"} for v in M.values())


class FakeWA:
    def __init__(self): self.sent = []
    def download_media(self, mid): return b"OGGDATA"
    def send_text(self, to, body): self.sent.append(("text", to, body))
    def send_audio(self, to, ogg): self.sent.append(("audio", to, len(ogg)))


def _payload(mid, kind="text", body="hello"):
    m = {"id": mid, "from": "919800000001", "type": kind}
    m.update({"text": {"body": body}} if kind == "text" else {"audio": {"id": "MEDIA1"}})
    return {"entry": [{"changes": [{"value": {"messages": [m], "statuses": [{"id": "x", "status": "delivered"}]}}]}]}


def test_whatsapp_dedupes_retried_deliveries(tmp_path):
    calls = []
    def fake_pipeline(**kw):
        calls.append(kw); return {"reply": "ok", "decision": "answer", "reason": "GROUNDED", "sources": [], "audio_url": None}
    wa = FakeWA(); mid = f"wamid.test.{tmp_path.name}"
    first = whatsapp.handle(_payload(mid, "audio"), wa, fake_pipeline)
    second = whatsapp.handle(_payload(mid, "audio"), wa, fake_pipeline)
    assert len(calls) == 1 and calls[0]["audio_bytes"] == b"OGGDATA"
    assert second[0]["skipped"] == "duplicate" and first[0]["decision"] == "answer"


def test_whatsapp_stop_deletes_data(tmp_path):
    wa = FakeWA()
    out = whatsapp.handle(_payload(f"wamid.stop.{tmp_path.name}", "text", "STOP"), wa, lambda **k: None)
    assert out[0]["deleted"] and any("deleted" in s[2] for s in wa.sent if s[0] == "text")


def test_signature_check(monkeypatch):
    import hashlib, hmac
    monkeypatch.setattr(whatsapp, "WA_APP_SECRET", "s3cret")
    body = b'{"a":1}'
    good = "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
    assert whatsapp.valid_signature(body, good) and not whatsapp.valid_signature(body, "sha256=bad")
