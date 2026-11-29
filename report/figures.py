import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
OUT = "report/shots/"
C = {"ch": "#dbeafe", "sp": "#fde68a", "ln": "#e9d5ff", "kb": "#d1fae5", "gen": "#fecaca", "plat": "#e5e7eb"}

def box(ax, x, y, w, h, t, k):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=C[k], ec="#334155", lw=1.1))
    ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=8)

def arr(ax, a, b, c="#334155"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, color=c, lw=1.1))

fig, ax = plt.subplots(figsize=(13, 6.6)); ax.set_xlim(0, 13); ax.set_ylim(0, 6.8); ax.axis("off")
box(ax, .1, 4.9, 1.8, 1.1, "Farmer\nWhatsApp voice note\nor web app", "ch")
box(ax, 2.3, 4.9, 1.9, 1.1, "Channel layer\nwebhook · dedupe\nffmpeg 16 kHz WAV + VAD", "ch")
box(ax, 4.6, 4.9, 1.9, 1.1, "ASR\nGemini audio / Whisper\ntranscript + confidence", "sp")
box(ax, 6.9, 4.9, 2.1, 1.1, "Understanding\nlanguage · intent · entities\nEnglish query rewrite", "ln")
box(ax, 9.4, 5.55, 1.7, .8, "Knowledge retrieval\n(advice, schemes)", "kb")
box(ax, 9.4, 4.45, 1.7, .8, "Live tools\nAgmarknet · Open-Meteo", "kb")
box(ax, 11.4, 4.6, 1.5, 1.6, "Qdrant (dense)\n+ BM25 → RRF\n→ cross-encoder\nrerank", "kb")
box(ax, 9.4, 2.6, 2.1, 1.1, "Grounded generation\nGemini, evidence-only,\nsource named", "gen")
box(ax, 6.9, 2.6, 2.1, 1.1, "Grounding check\n+ confidence gate\nanswer / repeat / refuse", "gen")
box(ax, 4.6, 2.6, 1.9, 1.1, "Translation (glossary)\nEN → Hindi / Marathi\n+ safety note", "ln")
box(ax, 2.3, 2.6, 1.9, 1.1, "TTS (neural Indic)\nOpus 20 kbps\n< 30 s reply", "sp")
box(ax, .1, 2.6, 1.8, 1.1, "Voice + text reply\nwith source and\n'data as of' date", "ch")
box(ax, .1, .3, 4.1, 1.3, "Knowledge ingestion\nPDF/HTML parse · clean · structure-aware chunks\nmetadata · de-dup · versions · approval flag", "kb")
box(ax, 4.6, .3, 4.4, 1.3, "Platform: FastAPI · SQLite/Postgres · logs\nPrometheus /metrics · cost & latency tracking\nconsent · retention purge · STOP deletion", "plat")
box(ax, 9.4, .3, 3.5, 1.3, "Admin console (role-based)\ndocs approval · glossary\nexpert review → eval set · dashboard", "plat")
for a, b in [((1.9, 5.45), (2.3, 5.45)), ((4.2, 5.45), (4.6, 5.45)), ((6.5, 5.45), (6.9, 5.45)), ((9.0, 5.6), (9.4, 5.9)),
             ((9.0, 5.3), (9.4, 4.85)), ((11.1, 5.95), (11.4, 5.6)), ((10.25, 4.45), (10.25, 3.7)), ((11.9, 4.6), (11.0, 3.7)),
             ((9.4, 3.15), (9.0, 3.15)), ((6.9, 3.15), (6.5, 3.15)), ((4.6, 3.15), (4.2, 3.15)), ((2.3, 3.15), (1.9, 3.15)),
             ((2.15, 1.6), (10.0, 4.45))]:
    arr(ax, a, b)
ax.text(6.5, 6.55, "Krishi Mitra – end-to-end architecture", ha="center", fontsize=13, weight="bold")
fig.tight_layout(); fig.savefig(OUT + "architecture.png", dpi=160); plt.close(fig)

rows = json.load(open("eval/retrieval_bench.json"))["rows"]
labels = [f"{r['embedding']}·{r['mode'].replace('hybrid_rerank','hyb+rerank')}·{r['query']}" for r in rows]
fig, ax = plt.subplots(figsize=(11, 5.2))
cols = ["#1f6f43" if r["embedding"] == "gemini" else "#86b49a" for r in rows]
ax.barh(range(len(rows)), [r["recall@5"] for r in rows], color=cols)
ax.scatter([r["mrr@5"] for r in rows], range(len(rows)), color="#b45309", zorder=3, s=18, label="MRR@5")
ax.axvline(.85, ls="--", color="#b91c1c", lw=1); ax.text(.852, len(rows) - .6, "target 85%", color="#b91c1c", fontsize=8)
ax.set_yticks(range(len(rows))); ax.set_yticklabels(labels, fontsize=7.5); ax.invert_yaxis(); ax.set_xlim(.5, 1.0)
ax.set_xlabel("Recall@5 (bars) / MRR@5 (dots)"); ax.legend(loc="lower right"); ax.grid(axis="x", alpha=.3)
ax.set_title("Retrieval benchmark – 41 gold questions (EN/HI/MR)")
fig.tight_layout(); fig.savefig(OUT + "retrieval_bench.png", dpi=150); plt.close(fig)

stages = ["nlu", "retrieval", "generation", "grounding+translation", "tts"]
data = {"Baseline (cold start,\ngemini-3.8 everywhere)": [3.95, 22.17, 4.84, 6.38 + 7.86, 3.56],
        "Warm models, MPS reranker,\nlite NLU/translation": [1.35, 1.14, 12.5, 1.38, 6.7],
        "+ gemini-3.5-flash generation\n(no thinking), ≤45-word answers": [1.30, 1.14, 2.2, 1.38, 3.5]}
fig, ax = plt.subplots(figsize=(10, 3.6)); left = [0] * 3; pal = ["#a78bfa", "#34d399", "#f87171", "#60a5fa", "#fbbf24"]
for i, s in enumerate(stages):
    v = [d[i] for d in data.values()]; ax.barh(list(data), v, left=left, color=pal[i], label=s)
    left = [a + b for a, b in zip(left, v)]
for y, t in enumerate(left): ax.text(t + .3, y, f"{t:.1f} s", va="center", fontsize=9)
ax.axvline(15, ls="--", color="#b91c1c"); ax.text(15.2, 2.4, "target 15 s", color="#b91c1c", fontsize=8)
ax.invert_yaxis(); ax.set_xlabel("seconds (text question → spoken reply)"); ax.legend(ncol=5, fontsize=7.5, loc="lower right")
ax.set_title("Latency optimisation (measured on the PM-KISAN / cotton test questions)")
fig.tight_layout(); fig.savefig(OUT + "latency.png", dpi=150); plt.close(fig)
print("figs ok")
