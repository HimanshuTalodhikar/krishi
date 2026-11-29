# Knowledge base

`sources.json` is the source register: one entry per document with publisher, URL, language, type, crops, states,
publication date and licence. The documents themselves (`kb/raw/`) are **not committed**, because they are
third-party publications. Download each `url` into `kb/raw/<file>`, then run:

```bash
python -m agri.ingest --approve-all     # parse, chunk, de-duplicate, embed, index
```

`glossary.json` is the trilingual (English / Hindi / Marathi) term list used by translation and query understanding.
