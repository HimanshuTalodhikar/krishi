"""Retrieval benchmark: Recall@5 and MRR for two embedding models x four retrieval modes x two query strategies
(translate-then-retrieve vs direct multilingual retrieval).   python -m eval.bench_retrieval"""
import json
import time

from agri import nlu
from agri.index import Index
from agri.retrieve import retrieve
from eval.common import EVAL, GOLD, is_hit

cache_p = EVAL / "nlu_cache.json"
cache = json.loads(cache_p.read_text()) if cache_p.exists() else {}
for q in GOLD:
    if str(q["id"]) not in cache:
        u = nlu.understand(q["question"])
        cache[str(q["id"])] = {"query_en": u.standalone_query_en, "intent": u.intent, "crop": u.entities.crop,
                               "state": u.entities.state}
cache_p.write_text(json.dumps(cache, ensure_ascii=False, indent=1))

Index.get()
rows = []
for model in ("e5", "gemini"):
    for mode in ("dense", "bm25", "hybrid", "hybrid_rerank"):
        for strat in ("translate", "direct", "both"):
            if mode == "bm25" and strat != "translate":
                continue
            r5 = mrr = 0; t0 = time.time()
            for q in GOLD:
                c = cache[str(q["id"])]
                if strat == "translate":   qe, qo = c["query_en"], None
                elif strat == "direct":    qe, qo = q["question"], None
                else:                      qe, qo = c["query_en"], q["question"]
                ps = retrieve(qe, qo, c["intent"], c["crop"], c["state"], k=5, mode=mode, model=model)
                ranks = [i for i, p in enumerate(ps) if is_hit(p, q)]
                r5 += bool(ranks); mrr += 1 / (ranks[0] + 1) if ranks else 0
            n = len(GOLD)
            rows.append({"embedding": model, "mode": mode, "query": strat, "recall@5": round(r5 / n, 3),
                         "mrr@5": round(mrr / n, 3), "ms_per_query": round(1000 * (time.time() - t0) / n)})
            print(rows[-1], flush=True)
(EVAL / "retrieval_bench.json").write_text(json.dumps({"n": len(GOLD), "rows": rows}, indent=1))
