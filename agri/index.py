"""Module 6: embeddings + vector store (Qdrant, embedded in-process) and a BM25 sparse index.
Two embedding models are supported and benchmarked: multilingual-e5-small (local) and gemini-embedding-001."""
import json
import re
from functools import lru_cache

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchAny, PointStruct, VectorParams
from rank_bm25 import BM25Okapi

from . import db, llm
from .config import DATA, EMBED_GEMINI, EMBED_LOCAL

EMB_VERSION = {"e5": f"{EMBED_LOCAL}@v1", "gemini": f"{EMBED_GEMINI}@768d-v1"}


@lru_cache
def _e5():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(EMBED_LOCAL)


def embed_passages(texts, model):
    if model == "e5":
        return _e5().encode([f"passage: {t}" for t in texts], normalize_embeddings=True, batch_size=32)
    v = np.array(llm.embed(texts, EMBED_GEMINI, "RETRIEVAL_DOCUMENT"))
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def embed_query(text, model):
    if model == "e5":
        return _e5().encode([f"query: {text}"], normalize_embeddings=True)[0]
    v = np.array(llm.embed([text], EMBED_GEMINI, "RETRIEVAL_QUERY")[0]); return v / np.linalg.norm(v)


def approved_chunks():
    return db.q("""SELECT c.id, c.text, c.section, d.id doc_id, d.file, d.title, d.publisher, d.url, d.doc_type, d.crops,
                   d.states, d.language, d.published, d.version FROM chunks c JOIN documents d ON d.id=c.doc_id
                   WHERE d.status='approved' AND c.version=d.version ORDER BY c.id""")


def _emb_path(model):
    return DATA / f"emb_{model}.npz"


def build(models=("e5", "gemini")):
    """Embed approved chunks that don't have an embedding yet (incremental) and persist per model+version."""
    rows = approved_chunks()
    for m in models:
        p = _emb_path(m)
        old = dict(np.load(p, allow_pickle=True)) if p.exists() else {}
        if old.get("version") is not None and str(old["version"]) != EMB_VERSION[m]:
            old = {}                                           # embedding model changed -> full re-embed
        have = dict(zip(old.get("ids", np.array([])).tolist(), old.get("vecs", np.zeros((0, 1)))))
        todo = [r for r in rows if r["id"] not in have]
        if todo:
            try:
                vecs = embed_passages([f"{r['title']} | {r['section']}\n{r['text']}" for r in todo], m)
            except Exception as e:
                print(f"[index] {m} embedding skipped: {e}"); continue
            have.update(zip([r["id"] for r in todo], vecs))
        ids = [r["id"] for r in rows if r["id"] in have]
        np.savez(p, ids=np.array(ids), vecs=np.array([have[i] for i in ids]), version=EMB_VERSION[m])
        print(f"[index] {m}: {len(ids)} vectors ({len(todo)} new)")
    Index.reset()


def tok(s: str):
    return re.findall(r"[a-z0-9ऀ-ॿ]+", s.lower())


class Index:
    _inst = None

    @classmethod
    def get(cls):
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    @classmethod
    def reset(cls):
        cls._inst = None

    def __init__(self):
        self.rows = {r["id"]: r for r in approved_chunks()}
        for r in self.rows.values():
            r["crops"] = json.loads(r["crops"] or "[]"); r["states"] = json.loads(r["states"] or "[]")
        self.qd = QdrantClient(":memory:")
        self.models = []
        for m in ("e5", "gemini"):
            p = _emb_path(m)
            if not p.exists():
                continue
            z = np.load(p, allow_pickle=True)
            ids = [int(i) for i in z["ids"] if int(i) in self.rows]
            if not ids:
                continue
            vecs = dict(zip(z["ids"].tolist(), z["vecs"]))
            self.qd.create_collection(f"kb_{m}", VectorParams(size=len(vecs[ids[0]]), distance=Distance.COSINE))
            self.qd.upsert(f"kb_{m}", [PointStruct(id=i, vector=vecs[i].tolist(), payload={
                "crops": self.rows[i]["crops"], "states": self.rows[i]["states"],
                "doc_type": self.rows[i]["doc_type"], "language": self.rows[i]["language"]}) for i in ids])
            self.models.append(m)
        _e5().encode(["query: warm-up"])                    # load model now, not on the first farmer query
        self.ids = list(self.rows)
        self.bm25 = BM25Okapi([tok(f"{self.rows[i]['title']} {self.rows[i]['section']} {self.rows[i]['text']}")
                               for i in self.ids]) if self.ids else None

    def dense(self, query, model="e5", k=30, crops=None, states=None, doc_types=None):
        if model not in self.models:
            return []
        must = []
        if crops: must.append(FieldCondition(key="crops", match=MatchAny(any=crops)))
        if states: must.append(FieldCondition(key="states", match=MatchAny(any=states)))
        if doc_types: must.append(FieldCondition(key="doc_type", match=MatchAny(any=doc_types)))
        res = self.qd.query_points(f"kb_{model}", query=embed_query(query, model).tolist(), limit=k,
                                   query_filter=Filter(must=must) if must else None).points
        return [(p.id, p.score) for p in res]

    def sparse(self, query, k=30, allowed=None):
        if not self.bm25:
            return []
        s = self.bm25.get_scores(tok(query))
        order = np.argsort(-s)
        out = [(self.ids[i], float(s[i])) for i in order if s[i] > 0 and (allowed is None or self.ids[i] in allowed)]
        return out[:k]
