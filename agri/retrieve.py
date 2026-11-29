"""Module 7: hybrid retrieval – dense (Qdrant) + BM25, Reciprocal Rank Fusion, cross-encoder reranking,
metadata-aware filtering (crop, state, document type)."""
from functools import lru_cache

from .config import EMBED_ACTIVE, RERANKER, TOP_K
from .index import Index

INTENT_DOCS = {"scheme": ["scheme"], "pest_disease": ["pest_advisory", "crop_guide"],
               "crop_advice": ["crop_guide", "pest_advisory"]}


@lru_cache
def _reranker():
    from sentence_transformers import CrossEncoder
    import torch
    dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    return CrossEncoder(RERANKER, device=dev, max_length=384)


def rrf(*ranked_lists, k=60):
    score = {}
    for lst in ranked_lists:
        for rank, (cid, _) in enumerate(lst):
            score[cid] = score.get(cid, 0.0) + 1.0 / (k + rank + 1)
    return sorted(score.items(), key=lambda t: -t[1])


def retrieve(query_en: str, query_orig: str | None = None, intent: str | None = None, crop: str | None = None,
             state: str | None = None, k: int = TOP_K, mode: str = "hybrid_rerank", model: str = EMBED_ACTIVE,
             use_filters: bool = True) -> list[dict]:
    """mode: dense | bm25 | hybrid | hybrid_rerank.  query_orig enables direct multilingual retrieval
    (dense search with the farmer's own words) fused with the translated query."""
    ix = Index.get()
    filt = {}
    if use_filters:
        filt["doc_types"] = INTENT_DOCS.get(intent)
        if crop and intent in ("crop_advice", "pest_disease"):
            filt["crops"] = [crop.lower()]
        if state:
            filt["states"] = [state.lower(), "all india"]

    def dense(q):
        hits = ix.dense(q, model, 30, **filt)
        if len(hits) < 3 and filt:                       # filter too strict -> fall back to unfiltered
            hits = ix.dense(q, model, 30)
        return hits

    allowed = None
    if filt:
        allowed = {i for i, _ in ix.dense(query_en, model, 200, **filt)} or None
    lists = []
    if mode in ("dense", "hybrid", "hybrid_rerank"):
        lists.append(dense(query_en))
        if query_orig and query_orig != query_en:
            lists.append(dense(query_orig))
    if mode in ("bm25", "hybrid", "hybrid_rerank"):
        lists.append(ix.sparse(query_en, 30, allowed))
    fused = rrf(*lists) if len(lists) > 1 else lists[0] if lists else []
    cands = [(cid, s) for cid, s in fused[:25]]
    out = [{**ix.rows[cid], "chunk_id": cid, "fused": s} for cid, s in cands]
    if mode == "hybrid_rerank" and out:
        scores = _reranker().predict([(query_en, f"{o['title']}. {o['section']}. {o['text']}") for o in out])
        for o, s in zip(out, scores):
            o["rerank"] = float(s)
        out.sort(key=lambda o: -o["rerank"])
    return out[:k]
