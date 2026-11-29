"""Download the knowledge-base documents listed in kb/sources.json into kb/raw/.
PDFs are saved as-is; HTML pages are reduced to their readable text (.txt).
    python scripts/fetch_kb.py          (then: python -m agri.ingest --approve-all)"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "kb" / "raw"; RAW.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"}


class Text(HTMLParser):
    SKIP = {"script", "style", "nav", "header", "footer", "noscript", "form", "aside"}

    def __init__(self):
        super().__init__(); self.depth = 0; self.out = []

    def handle_starttag(self, tag, a):
        if tag in self.SKIP: self.depth += 1
        if tag in ("p", "br", "li", "h1", "h2", "h3", "h4", "tr", "div"): self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.depth: self.depth -= 1

    def handle_data(self, d):
        if not self.depth: self.out.append(d)


def main():
    reg = json.loads((ROOT / "kb" / "sources.json").read_text())
    ok = fail = 0
    for m in reg:
        dest = RAW / m["file"]
        if dest.exists():
            ok += 1; continue
        try:
            r = httpx.get(m["url"], headers=UA, timeout=60, follow_redirects=True); r.raise_for_status()
            if dest.suffix == ".pdf":
                if not r.content.startswith(b"%PDF"): raise ValueError("not a PDF")
                dest.write_bytes(r.content)
            else:
                p = Text(); p.feed(r.text)
                txt = re.sub(r"\n\s*\n+", "\n\n", "".join(p.out)).strip()
                dest.write_text(f"Source: {m['publisher']}\nURL: {m['url']}\n\n{txt}", encoding="utf-8")
            ok += 1; print("ok  ", m["file"])
        except Exception as e:
            fail += 1; print("FAIL", m["file"], "-", e, file=sys.stderr)
    print(f"{ok} available, {fail} failed (download failed files manually from their URL)")


if __name__ == "__main__":
    main()
