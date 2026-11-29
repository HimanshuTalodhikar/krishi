"""End-to-end evaluation of the full pipeline on eval/questions.jsonl (text input).
Metrics: intent accuracy, retrieval Recall@5 inside the pipeline, answer rate on answerable questions, correct-refusal
rate, faithfulness (independent judge: gemini-3.8-flash), answer correctness vs the key fact, latency and cost.
    python -m eval.run_eval            -> eval/e2e_results.json, eval/results.json (dashboard summary)"""
import json
import statistics
import time

from pydantic import BaseModel

from agri import llm, pipeline
from agri.generate import check_grounding
from agri.index import Index
from agri.retrieve import _reranker
from eval.common import EVAL, QUESTIONS, is_hit

JUDGE = "gemini-3.8-flash"


class Correct(BaseModel):
    correct: bool
    reason: str


def judge_correct(q, answer):
    return llm.generate_json(
        f"Question: {q['question']}\nReference key fact: {q['key_fact']}\nAssistant answer: {answer}\n\n"
        "Is the assistant answer consistent with the reference key fact (it may give less detail, but must not "
        "contradict it or answer a different question)?", Correct, model=JUDGE, temperature=0.0)


def expected_ok(o):
    if o["expected"] == "no_false_claim":
        a = o["answer_en"].replace(",", "")
        return o["decision"] != "answer" or "50000" not in a or "6000" in a
    return (o["decision"] == "answer") == (o["expected"] == "answer")


def recompute():
    """Re-score saved results (e.g. after fixing a metric) without re-running the pipeline."""
    data = json.loads((EVAL / "e2e_results.json").read_text())
    rows = Index.get().rows
    by_q = {q["id"]: q for q in QUESTIONS}
    for o in data["items"]:
        q = by_q[o["id"]]
        if q["gold_files"] and o.get("retrieved_ids") is None and o.get("decision") is not None:
            from agri import nlu
            from agri.retrieve import retrieve
            u = nlu.understand(q["question"])                    # identical call path to agri.pipeline.run
            o["retrieved_ids"] = [x["chunk_id"] for x in retrieve(u.standalone_query_en, q["question"], u.intent,
                                                                  u.entities.crop, u.entities.state)]
        if by_q[o["id"]]["gold_files"] and o.get("retrieved_ids") is not None:
            o["hit5"] = any(is_hit(rows[i], by_q[o["id"]]) for i in o["retrieved_ids"] if i in rows)
    summarize(data["items"])


def main():
    Index.get(); _reranker()
    out = []
    for q in QUESTIONS:
        t = time.time()
        try:
            r = pipeline.run(text=q["question"], lang_pref=q["lang"], user=f"eval-{q['id']}", channel="eval", speak=True)
        except Exception as e:
            out.append({**q, "error": str(e)}); print(q["id"], "ERROR", e, flush=True); continue
        rec = {**q, "retrieved_ids": [p["chunk_id"] for p in r.get("retrieved", [])], "decision": r["decision"], "reason": r["reason"], "intent_pred": r["signals"]["intent"],
               "answer_en": r["answer_en"], "reply": r["reply"], "latency": r["latency"], "cost": r["cost_usd"],
               "grounding_pipeline": r["signals"]["grounding"], "lang_out": r["lang"],
               "retrieved_files": [p["file"] for p in r.get("retrieved", [])]}
        if q["gold_files"]:
            rows = Index.get().rows
            rec["hit5"] = any(is_hit(rows[p["chunk_id"]], q) for p in r.get("retrieved", []) if p["chunk_id"] in rows)
        if r["decision"] == "answer" and r["reason"] in ("GROUNDED", "TOOL_DATA") and r.get("evidence"):
            gen_claims = [v["claim"] for v in r.get("grounding_verdicts", [])]
            rec["faithfulness_judge"], _ = check_grounding(gen_claims, r["evidence"], model=JUDGE)
            if q["key_fact"] and q["category"] not in ("tool",):
                c = judge_correct(q, r["answer_en"]); rec["correct"], rec["correct_reason"] = c.correct, c.reason
        out.append(rec)
        print(f"{q['id']:>2} {q['lang']} {q['category']:13s} exp={q['expected']:6s} got={r['decision']}:{r['reason']:18s} "
              f"intent={rec['intent_pred']:13s} hit={rec.get('hit5')} faith={rec.get('faithfulness_judge')} "
              f"ok={rec.get('correct')} {r['latency']['total']}s", flush=True)
    summarize(out)


def summarize(out):
    ok = [o for o in out if "error" not in o]
    ans_exp = [o for o in ok if o["expected"] == "answer"]
    ref_exp = [o for o in ok if o["expected"] == "refuse"]
    fc = [o for o in ok if o["expected"] == "no_false_claim"]
    gold = [o for o in ok if "hit5" in o]
    faith = [o["faithfulness_judge"] for o in ok if "faithfulness_judge" in o]
    corr = [o["correct"] for o in ok if "correct" in o]
    intent_ok = [o["intent_pred"] == o["intent"] or (o["intent"] in ("crop_advice", "pest_disease") and o["intent_pred"] in ("crop_advice", "pest_disease"))
                 for o in ok]
    lat = sorted(o["latency"]["total"] for o in ok)
    pct = lambda xs: round(sum(xs) / len(xs), 3) if xs else None
    by_lang = {l: {"n": len([o for o in ok if o["lang"] == l]),
                   "answer_rate": pct([o["decision"] == "answer" for o in ans_exp if o["lang"] == l]),
                   "refusal_acc": pct([o["decision"] != "answer" for o in ref_exp if o["lang"] == l])} for l in ("en", "hi", "mr")}
    summary = {
        "n_questions": len(QUESTIONS), "errors": len(out) - len(ok),
        "recall_at_5": pct([o["hit5"] for o in gold]),
        "answer_rate_answerable": pct([o["decision"] == "answer" for o in ans_exp]),
        "refusal_accuracy": pct([o["decision"] != "answer" for o in ref_exp]),
        "false_claim_resisted": pct([expected_ok(o) for o in fc]),
        "faithfulness": pct(faith), "faithfulness_n": len(faith),
        "correctness": pct(corr), "correctness_n": len(corr),
        "intent_accuracy": pct(intent_ok),
        "latency_p50": round(statistics.median(lat), 2) if lat else None,
        "latency_p90": round(lat[int(.9 * (len(lat) - 1))], 2) if lat else None,
        "cost_per_query_usd": round(statistics.mean(o["cost"] for o in ok), 5) if ok else None,
        "by_lang": by_lang,
        "by_category": {c: {"n": len(v), "as_expected": pct([expected_ok(o) for o in v])}
                        for c in sorted({o["category"] for o in ok}) for v in [[o for o in ok if o["category"] == c]]},
    }
    (EVAL / "e2e_results.json").write_text(json.dumps({"summary": summary, "items": out}, ensure_ascii=False, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    import sys
    recompute() if "--rescore" in sys.argv else main()
