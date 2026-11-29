"""Translation benchmark (EN -> HI / MR, the answer direction): chrF++ against human references and glossary-term
accuracy, for two Gemini models with and without glossary constraints.   python -m eval.bench_translation"""
import json

import sacrebleu

from agri import glossary
from agri.translate import translate
from eval.common import EVAL

refs = json.loads((EVAL / "translation_refs.json").read_text())
G = {g["en"]: g for g in glossary.terms()}
configs = [("gemini-3.5-flash-lite", True), ("gemini-3.5-flash-lite", False), ("gemini-3.8-flash", True)]
rows, samples = [], []
for model, use_g in configs:
    for lang in ("hi", "mr"):
        hyps = [translate(r["en"], "en", lang, use_glossary=use_g, model=model) for r in refs]
        chrf = sacrebleu.corpus_chrf(hyps, [[r[lang] for r in refs]], word_order=2).score
        hit = tot = 0
        for r, h in zip(refs, hyps):
            for t in r["terms"]:
                variants = [v.strip() for v in G[t][lang].split("/")]
                tot += 1; hit += any(v in h for v in variants)
        rows.append({"model": model, "glossary": use_g, "lang": lang, "chrF++": round(chrf, 1),
                     "term_accuracy": round(hit / tot, 3)})
        samples.append({"model": model, "glossary": use_g, "lang": lang, "examples": list(zip([r["en"] for r in refs[:3]], hyps[:3]))})
        print(rows[-1], flush=True)
(EVAL / "translation_bench.json").write_text(json.dumps({"n": len(refs), "rows": rows, "samples": samples},
                                                         ensure_ascii=False, indent=1))
