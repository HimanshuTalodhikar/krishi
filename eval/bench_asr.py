"""ASR benchmark on synthetic speech (neural TTS voices, two speakers per language) under clean and noisy conditions.
Engines: Gemini 3.8 Flash, Gemini 3.5 Flash-Lite, Whisper-small (faster-whisper int8). Metrics: WER, CER, mean confidence.
NOTE: synthetic speech is a lower bound on difficulty; consented field recordings are required before a pilot.
    python -m eval.bench_asr        -> eval/asr_bench.json"""
import json
import re
import time
import unicodedata

import jiwer

from agri import asr, audio, tts
from agri.config import DATA
from eval.common import EVAL, QUESTIONS

VOICES = {"hi": ["hi-IN-SwaraNeural", "hi-IN-MadhurNeural"], "mr": ["mr-IN-AarohiNeural", "mr-IN-ManoharNeural"],
          "en": ["en-IN-NeerjaNeural", "en-IN-PrabhatNeural"]}
DIG = str.maketrans("०१२३४५६७८९", "0123456789")


def norm(s):
    s = unicodedata.normalize("NFC", s).translate(DIG).lower()
    s = re.sub(r"[।॥,.?!:;\"'()\-–—/]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def main():
    pick = [q for q in QUESTIONS if q["lang"] == "hi"][:7] + [q for q in QUESTIONS if q["lang"] == "mr"][:7] + \
           [q for q in QUESTIONS if q["lang"] == "en"][:4]
    cache = DATA / "asr_audio"; cache.mkdir(exist_ok=True)
    import asyncio
    clips = []
    for i, q in enumerate(pick):
        voice = VOICES[q["lang"]][i % 2]
        p = cache / f"{q['id']}_{voice}.wav"
        if not p.exists():
            mp3 = asyncio.run(tts._edge(q["question"], voice)); p.write_bytes(audio.normalize(mp3))
        clean = p.read_bytes()
        clips.append((q, voice, {"clean": clean, "snr10": audio.add_noise(clean, 10), "snr5": audio.add_noise(clean, 5)}))
    engines = {"gemini-3.8-flash": lambda w: asr.transcribe_gemini(w, "gemini-3.8-flash"),
               "gemini-3.5-flash-lite": lambda w: asr.transcribe_gemini(w, "gemini-3.5-flash-lite"),
               "whisper-small": asr.transcribe_whisper}
    import sys
    only = sys.argv[1:]                               # optional: rerun only some engines and merge
    old = json.loads((EVAL / "asr_bench.json").read_text()) if only and (EVAL / "asr_bench.json").exists() else {"rows": [], "items": []}
    rows = [r for r in old["rows"] if r["engine"] not in only]; items = [i for i in old["items"] if i["engine"] not in only]
    for name, fn in engines.items():
        if only and name not in only:
            continue
        for cond in ("clean", "snr10", "snr5"):
            for lang in ("hi", "mr", "en"):
                refs, hyps, confs, t0, lid = [], [], [], time.time(), []
                sel = [c for c in clips if c[0]["lang"] == lang]
                for q, voice, wavs in sel:
                    try:
                        r = fn(wavs[cond])
                    except Exception as e:
                        r = {"transcript": "", "confidence": 0.0, "language": "?"}
                    refs.append(norm(q["question"])); hyps.append(norm(r["transcript"]) or "∅")
                    confs.append(r["confidence"]); lid.append(r.get("language") == lang)
                    items.append({"engine": name, "cond": cond, "lang": lang, "voice": voice, "ref": q["question"],
                                  "hyp": r["transcript"], "conf": r["confidence"]})
                row = {"engine": name, "condition": cond, "lang": lang, "n": len(sel),
                       "wer": round(jiwer.wer(refs, hyps), 3), "cer": round(jiwer.cer(refs, hyps), 3),
                       "mean_conf": round(sum(confs) / len(confs), 3), "lang_id_acc": round(sum(lid) / len(lid), 3),
                       "sec_per_clip": round((time.time() - t0) / len(sel), 2)}
                rows.append(row); print(row, flush=True)
    (EVAL / "asr_bench.json").write_text(json.dumps({"rows": rows, "items": items}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
