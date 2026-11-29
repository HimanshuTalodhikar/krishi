PY=.venv/bin/python
setup:      ; uv venv -p 3.12 .venv && uv pip install --python $(PY) -r requirements.txt
kb:         ; $(PY) scripts/fetch_kb.py && $(PY) -m agri.ingest --approve-all
run:        ; .venv/bin/uvicorn server:app --port 8000
test:       ; $(PY) -m pytest -q tests
eval:       ; $(PY) -m eval.bench_retrieval && $(PY) -m eval.bench_translation && $(PY) -m eval.bench_asr && $(PY) -m eval.run_eval
report:     ; $(PY) report/figures.py && $(PY) report/make_report.py
.PHONY: setup kb run test eval report
