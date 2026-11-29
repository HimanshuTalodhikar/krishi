"""Module 1 (channel half): WhatsApp Business Cloud API – webhook verification, signature check,
idempotent message handling, media download, replies with retry/backoff, delivery-status tracking."""
import hashlib
import hmac
import logging
import time

import httpx

from . import db
from .config import AUDIO_DIR, GRAPH, WA_APP_SECRET, WA_PHONE_ID, WA_TOKEN
from .pipeline import user_hash

log = logging.getLogger("whatsapp")


class CloudAPI:
    """Real transport. Tests inject a fake with the same three methods."""
    def __init__(self, token=WA_TOKEN, phone_id=WA_PHONE_ID):
        self.h = {"Authorization": f"Bearer {token}"}; self.phone_id = phone_id

    def _retry(self, fn, tries=3):
        for i in range(tries):
            try:
                r = fn(); r.raise_for_status(); return r
            except httpx.HTTPError:
                if i == tries - 1: raise
                time.sleep(2 ** i)

    def download_media(self, media_id: str) -> bytes:
        meta = self._retry(lambda: httpx.get(f"{GRAPH}/{media_id}", headers=self.h, timeout=15)).json()
        return self._retry(lambda: httpx.get(meta["url"], headers=self.h, timeout=30)).content

    def send_text(self, to: str, body: str):
        self._retry(lambda: httpx.post(f"{GRAPH}/{self.phone_id}/messages", headers=self.h, timeout=15, json={
            "messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body[:4000]}}))

    def send_audio(self, to: str, ogg: bytes):
        up = self._retry(lambda: httpx.post(f"{GRAPH}/{self.phone_id}/media", headers=self.h, timeout=30,
                                            data={"messaging_product": "whatsapp", "type": "audio/ogg"},
                                            files={"file": ("reply.ogg", ogg, "audio/ogg")})).json()
        self._retry(lambda: httpx.post(f"{GRAPH}/{self.phone_id}/messages", headers=self.h, timeout=15, json={
            "messaging_product": "whatsapp", "to": to, "type": "audio", "audio": {"id": up["id"]}}))


class DryRun:
    """Used when no WhatsApp credentials are configured: replies are recorded instead of sent, so the full webhook
    flow can be exercised locally with simulated payloads (see README)."""
    def __init__(self):
        self.sent = []

    def download_media(self, media_id: str) -> bytes:
        p = AUDIO_DIR / f"{media_id}"           # local test: media id = file name of an audio file in data/audio
        if not p.exists():
            raise FileNotFoundError(f"dry-run media {media_id} not found in {AUDIO_DIR}")
        return p.read_bytes()

    def send_text(self, to, body):
        self.sent.append({"type": "text", "to": to, "body": body})

    def send_audio(self, to, ogg):
        self.sent.append({"type": "audio", "to": to, "bytes": len(ogg)})


def transport():
    return CloudAPI() if WA_TOKEN and WA_PHONE_ID else DryRun()


def valid_signature(body: bytes, header: str | None) -> bool:
    if not WA_APP_SECRET:                       # signature check disabled in local dev
        return True
    if not header or not header.startswith("sha256="):
        return False
    mac = hmac.new(WA_APP_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(mac, header[7:])


CONSENT_TEXT = ("Krishi Mitra: your voice notes are used only to answer your question and are deleted after 30 days. "
                "Reply STOP anytime to delete your data. Guidance is informational only.")


def extract_messages(payload: dict):
    """Yield (msg_id, from, kind, content) for every inbound message; status callbacks are returned separately."""
    msgs, statuses = [], []
    for entry in payload.get("entry", []):
        for ch in entry.get("changes", []):
            v = ch.get("value", {})
            statuses += v.get("statuses", [])
            for m in v.get("messages", []):
                kind = m.get("type")
                content = (m.get("text", {}).get("body") if kind == "text"
                           else m.get("audio", {}).get("id") if kind == "audio" else None)
                msgs.append((m["id"], m["from"], kind, content))
    return msgs, statuses


def handle(payload: dict, transport, run_pipeline) -> list[dict]:
    """Process a webhook payload. Duplicate deliveries (WhatsApp retries) are ignored by message id."""
    msgs, statuses = extract_messages(payload)
    for s in statuses:
        log.info("status %s -> %s", s.get("id"), s.get("status"))
    out = []
    for mid, frm, kind, content in msgs:
        if db.seen_message(mid):
            out.append({"id": mid, "skipped": "duplicate"}); continue
        uh = user_hash(frm)
        sess = db.session(uh)
        if not sess or not sess.get("consent"):
            transport.send_text(frm, CONSENT_TEXT)
        if kind == "text" and content and content.strip().upper() == "STOP":
            db.x("DELETE FROM sessions WHERE user_hash=?", (uh,))
            db.x("UPDATE interactions SET transcript=NULL, audio_path=NULL WHERE user_hash=?", (uh,))
            transport.send_text(frm, "Your data has been deleted."); out.append({"id": mid, "deleted": True}); continue
        try:
            if kind == "audio":
                res = run_pipeline(audio_bytes=transport.download_media(content), user=frm, channel="whatsapp")
            elif kind == "text":
                res = run_pipeline(text=content, user=frm, channel="whatsapp")
            else:
                transport.send_text(frm, "Please send a voice note or a text question."); continue
            db.session_update(uh, consent=1)
            if res.get("audio_url"):
                transport.send_audio(frm, (AUDIO_DIR / res["audio_url"].split("/")[-1]).read_bytes())
            src = "; ".join(s.get("publisher", "") for s in res.get("sources", [])[:2])
            transport.send_text(frm, res["reply"] + (f"\n\nSource: {src}" if src and res["decision"] == "answer" else ""))
            out.append({"id": mid, "decision": res["decision"], "reason": res["reason"]})
        except Exception as ex:
            log.exception("pipeline failed")
            transport.send_text(frm, "Sorry, something went wrong. Please try again, or call Kisan Call Centre 1800-180-1551.")
            out.append({"id": mid, "error": str(ex)})
    return out
