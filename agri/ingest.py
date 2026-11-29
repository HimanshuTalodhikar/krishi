"""Module 5: knowledge ingestion – parse, clean, structure-aware chunking, metadata, de-duplication,
versioning and approval status. Only APPROVED documents are ever indexed for retrieval.

    python -m agri.ingest                 # ingest kb/sources.json as 'pending'
    python -m agri.ingest --approve-all   # seed run: mark register documents approved (reviewed source list)
"""
import argparse
import hashlib
import json
import re
import time
from pathlib import Path

from . import db
from .config import KB_DIR, RAW_DIR

MAX_CHARS, MIN_CHARS = 1000, 120


def parse(path: Path) -> list[tuple[int, str]]:
    """Returns [(page_no, text)]."""
    if path.suffix.lower() == ".pdf":
        import fitz
        with fitz.open(path) as d:
            return [(i + 1, p.get_text("text")) for i, p in enumerate(d)]
    return [(1, path.read_text(encoding="utf-8", errors="ignore"))]


def clean(pages: list[tuple[int, str]]) -> list[tuple[int, str]]:
    # drop lines repeated on many pages (running headers/footers) and bare page numbers
    from collections import Counter
    cnt = Counter(l.strip() for _, t in pages for l in set(t.splitlines()) if l.strip())
    rep = {l for l, c in cnt.items() if len(pages) > 3 and c > len(pages) * 0.5 and len(l) < 80}
    out = []
    for no, t in pages:
        t = re.sub(r"-\n(?=[a-z])", "", t)                       # de-hyphenate
        lines = [l.rstrip() for l in t.splitlines()
                 if l.strip() and l.strip() not in rep and not re.fullmatch(r"\s*(page\s*)?\d+\s*", l, re.I)]
        out.append((no, "\n".join(lines)))
    return out


def _is_heading(line: str) -> bool:
    s = line.strip()
    return (3 < len(s) < 90 and not s.endswith((".", ",", ";")) and
            (re.match(r"^(\d+(\.\d+)*|[A-Z]\.|[IVX]+\.)\s", s) or s.isupper() or s.endswith(":")
             or (s.istitle() and len(s.split()) <= 8)))


def chunk(pages: list[tuple[int, str]], title: str) -> list[dict]:
    """Structure-aware: paragraphs are grouped under their nearest heading up to MAX_CHARS; every chunk carries
    the document title + section so it is self-describing for retrieval and citation."""
    blocks, section = [], title
    for no, t in pages:
        para = []
        for line in t.splitlines() + [""]:
            if _is_heading(line):
                if para: blocks.append((section, no, " ".join(para))); para = []
                section = line.strip().rstrip(":")
            elif not line.strip() or (para and para[-1].endswith((".", "।", ":", "?")) and len(" ".join(para)) > 300):
                if para: blocks.append((section, no, " ".join(para))); para = []
                if line.strip(): para.append(line.strip())
            else:
                para.append(line.strip())
    chunks, cur, cur_sec, cur_page = [], "", None, 1
    for sec, no, text in blocks:
        text = re.sub(r"\s+", " ", text).strip()
        if cur and (sec != cur_sec or len(cur) + len(text) > MAX_CHARS):
            chunks.append({"section": cur_sec, "page": cur_page, "text": cur}); cur = ""
        if not cur:
            cur_sec, cur_page = sec, no
        while len(text) > MAX_CHARS:                   # very long paragraph: split on sentence boundary
            cut = max(text.rfind(". ", 0, MAX_CHARS), text.rfind("। ", 0, MAX_CHARS), MAX_CHARS // 2)
            chunks.append({"section": sec, "page": no, "text": (cur + " " + text[:cut + 1]).strip()})
            cur, text = "", text[cut + 1:].strip()
        cur = (cur + " " + text).strip()
    if cur:
        chunks.append({"section": cur_sec, "page": cur_page, "text": cur})
    return [c for c in chunks if len(c["text"]) >= MIN_CHARS]


def _norm_hash(s: str) -> str:
    return hashlib.sha1(re.sub(r"\W+", "", s.lower()).encode()).hexdigest()


def ingest_one(meta: dict, approve_by: str | None = None) -> str:
    path = RAW_DIR / meta["file"]
    pages = clean(parse(path))
    full = "\n".join(t for _, t in pages)
    h = _norm_hash(full)
    if db.q("SELECT id FROM documents WHERE content_hash=?", (h,), one=True):
        return "duplicate"
    prev = db.q("SELECT * FROM documents WHERE file=? ORDER BY version DESC", (meta["file"],), one=True)
    version = (prev["version"] + 1) if prev else 1
    if prev:  # superseded version is retired, never served again
        db.x("UPDATE documents SET status='superseded' WHERE file=? AND id!=?", (meta["file"], -1))
    norm = lambda xs: [s.strip().lower() for s in (xs or [])]
    doc_id = db.x("""INSERT INTO documents(file,title,publisher,url,language,doc_type,crops,states,published,licence,
                    content_hash,version,status,approved_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (meta["file"], meta.get("title"), meta.get("publisher"), meta.get("url"), meta.get("language", "en"),
                   meta.get("doc_type"), json.dumps(norm(meta.get("crops"))), json.dumps(norm(meta.get("states"))),
                   str(meta.get("published", "unknown")), meta.get("licence"), h, version,
                   "approved" if approve_by else "pending", approve_by, time.time()))
    seen = {r["hash"] for r in db.q("SELECT hash FROM chunks")}
    n = 0
    for i, c in enumerate(chunk(pages, meta.get("title", meta["file"]))):
        ch = _norm_hash(c["text"])
        if ch in seen:                                # near-identical passage already in KB
            continue
        seen.add(ch)
        db.x("INSERT INTO chunks(doc_id,version,idx,section,text,hash) VALUES(?,?,?,?,?,?)",
             (doc_id, version, i, f"{c['section']} (p.{c['page']})", c["text"], ch)); n += 1
    db.x("UPDATE documents SET n_chunks=? WHERE id=?", (n, doc_id))
    return f"v{version}:{n} chunks"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--approve-all", action="store_true")
    a = ap.parse_args()
    reg = json.loads((KB_DIR / "sources.json").read_text())
    for m in reg:
        if not (RAW_DIR / m["file"]).exists():
            print("missing", m["file"]); continue
        print(f"{m['file'][:55]:55s} {ingest_one(m, 'seed-review' if a.approve_all else None)}")
    from .index import build
    build()


if __name__ == "__main__":
    main()
