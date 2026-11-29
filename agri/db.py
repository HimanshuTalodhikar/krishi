"""Relational store (SQLite for the prototype; schema is Postgres-compatible)."""
import json
import sqlite3
import threading
import time

from .config import DB_PATH

_lock = threading.Lock()
SCHEMA = """
CREATE TABLE IF NOT EXISTS documents(
  id INTEGER PRIMARY KEY, file TEXT, title TEXT, publisher TEXT, url TEXT, language TEXT, doc_type TEXT,
  crops TEXT, states TEXT, published TEXT, licence TEXT, content_hash TEXT, version INTEGER DEFAULT 1,
  status TEXT DEFAULT 'pending', approved_by TEXT, created_at REAL, n_chunks INTEGER DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS doc_hash ON documents(content_hash);
CREATE TABLE IF NOT EXISTS chunks(
  id INTEGER PRIMARY KEY, doc_id INTEGER, version INTEGER, idx INTEGER, section TEXT, text TEXT, hash TEXT);
CREATE INDEX IF NOT EXISTS chunk_doc ON chunks(doc_id);
CREATE TABLE IF NOT EXISTS glossary(id INTEGER PRIMARY KEY, en TEXT UNIQUE, hi TEXT, mr TEXT, type TEXT);
CREATE TABLE IF NOT EXISTS interactions(
  id INTEGER PRIMARY KEY, ts REAL, channel TEXT, user_hash TEXT, lang TEXT, input_type TEXT, transcript TEXT,
  asr_conf REAL, intent TEXT, entities TEXT, query_en TEXT, decision TEXT, reason TEXT, answer_en TEXT,
  answer_local TEXT, sources TEXT, scores TEXT, latency TEXT, tokens_in INTEGER, tokens_out INTEGER, cost REAL,
  feedback INTEGER, reviewed INTEGER DEFAULT 0, corrected_answer TEXT, audio_path TEXT);
CREATE TABLE IF NOT EXISTS processed_messages(msg_id TEXT PRIMARY KEY, ts REAL);
CREATE TABLE IF NOT EXISTS sessions(user_hash TEXT PRIMARY KEY, lang TEXT, location TEXT, state TEXT,
  consent INTEGER DEFAULT 0, last_query TEXT, updated REAL);
CREATE TABLE IF NOT EXISTS eval_cases(id INTEGER PRIMARY KEY, question TEXT, lang TEXT, expected TEXT,
  source_doc TEXT, answerable INTEGER, added_by TEXT, ts REAL);
"""


def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


_c = conn()
_c.executescript(SCHEMA)


def q(sql, args=(), one=False):
    with _lock:
        cur = _c.execute(sql, args)
        rows = [dict(r) for r in cur.fetchall()]
    return (rows[0] if rows else None) if one else rows


def x(sql, args=()):
    with _lock:
        cur = _c.execute(sql, args); _c.commit()
        return cur.lastrowid


# ---- glossary
def glossary_all():
    return q("SELECT * FROM glossary ORDER BY type, en")


def glossary_upsert(en, hi, mr, type_=""):
    x("INSERT INTO glossary(en,hi,mr,type) VALUES(?,?,?,?) ON CONFLICT(en) DO UPDATE SET hi=?,mr=?,type=?",
      (en, hi, mr, type_, hi, mr, type_))


# ---- WhatsApp idempotency
def seen_message(msg_id: str) -> bool:
    """Returns True if already processed; otherwise records it atomically."""
    with _lock:
        try:
            _c.execute("INSERT INTO processed_messages VALUES(?,?)", (msg_id, time.time())); _c.commit()
            return False
        except sqlite3.IntegrityError:
            return True


# ---- sessions
def session(user_hash):
    return q("SELECT * FROM sessions WHERE user_hash=?", (user_hash,), one=True)


def session_update(user_hash, **kw):
    s = session(user_hash) or {"user_hash": user_hash, "lang": None, "location": None, "state": None,
                               "consent": 0, "last_query": None}
    s.update({k: v for k, v in kw.items() if v is not None}); s["updated"] = time.time()
    x("INSERT OR REPLACE INTO sessions VALUES(:user_hash,:lang,:location,:state,:consent,:last_query,:updated)", s)
    return s


# ---- interactions
def log_interaction(rec: dict) -> int:
    rec = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v) for k, v in rec.items()}
    cols = ",".join(rec); qs = ",".join("?" * len(rec))
    return x(f"INSERT INTO interactions({cols}) VALUES({qs})", tuple(rec.values()))
