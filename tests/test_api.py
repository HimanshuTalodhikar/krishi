"""API tests (no model loading: TestClient is used without the lifespan context)."""
from fastapi.testclient import TestClient

import server

c = TestClient(server.app)


def test_whatsapp_verification():
    ok = c.get("/webhook/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "agri-verify-token",
                                            "hub.challenge": "1234"})
    assert ok.status_code == 200 and ok.text == "1234"
    assert c.get("/webhook/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "wrong",
                                              "hub.challenge": "1"}).status_code == 403


def test_admin_requires_token_and_role():
    assert c.get("/api/admin/documents").status_code == 403
    assert c.get("/api/admin/documents", headers={"Authorization": "Bearer analyst-dev-token"}).status_code == 200
    # analysts cannot approve documents or edit the glossary
    assert c.post("/api/admin/documents/1/approve", headers={"Authorization": "Bearer analyst-dev-token"}).status_code == 403
    assert c.post("/api/admin/glossary", json={"en": "x", "hi": "x", "mr": "x"},
                  headers={"Authorization": "Bearer reviewer-dev-token"}).status_code == 403


def test_ask_requires_input():
    assert c.post("/api/ask", data={"lang": "hi"}).status_code == 422


def test_prometheus_metrics_format():
    r = c.get("/metrics")
    assert r.status_code == 200 and "agri_latency_seconds_count" in r.text
