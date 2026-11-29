FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Build the knowledge base at image build time (needs GEMINI_API_KEY only for the optional Gemini embeddings)
RUN python scripts/fetch_kb.py || true
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "[ -f data/emb_e5.npz ] || python -m agri.ingest --approve-all; uvicorn server:app --host 0.0.0.0 --port ${PORT}"]
