import json
from pathlib import Path

EVAL = Path(__file__).parent
QUESTIONS = [json.loads(l) for l in open(EVAL / "questions.jsonl")]
GOLD = [q for q in QUESTIONS if q["gold_files"]]


def is_hit(passage: dict, q: dict) -> bool:
    if passage["file"] not in q["gold_files"]:
        return False
    return not q["gold_kw"] or any(k.lower() in passage["text"].lower() for k in q["gold_kw"])
