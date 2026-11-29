"""Domain glossary (crop, pest, chemical, scheme terms in en/hi/mr). Injected into translation and NLU prompts
so terms like 'गुलाबी बोंडअळी' map to 'pink bollworm' and back without being paraphrased."""
import json
import re

from .config import KB_DIR
from . import db

SEED = KB_DIR / "glossary.json"


def terms() -> list[dict]:
    rows = db.glossary_all()
    if not rows:
        for t in json.loads(SEED.read_text()):
            db.glossary_upsert(t["en"], t["hi"], t["mr"], t.get("type", ""))
        rows = db.glossary_all()
    return rows


def _variants(s: str):
    return [v.strip().lower() for v in re.split(r"[/()]", s) if len(v.strip()) > 1]


def matches(text: str) -> list[dict]:
    t = text.lower()
    return [g for g in terms() if any(v in t for k in ("en", "hi", "mr") for v in _variants(g[k]))]


def glossary_hint(text: str) -> str:
    m = matches(text)
    if not m:
        return ""
    lines = "\n".join(f"- {g['en']} = {g['hi']} (Hindi) = {g['mr']} (Marathi)" for g in m)
    return f"Use these exact agricultural term equivalents:\n{lines}\n"
