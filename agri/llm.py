"""Thin Gemini wrapper: JSON-schema calls, retries, token/latency accounting."""
import time

from google import genai
from google.genai import types
from pydantic import BaseModel

from .config import GEMINI_API_KEY, LLM_MODEL

_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

# Rough public list prices (USD per 1M tokens) used only for cost-per-query estimates.
PRICE = {"in": 0.30, "out": 2.50}
USAGE = {"calls": 0, "in": 0, "out": 0}


def client():
    if _client is None:
        raise RuntimeError("GEMINI_API_KEY missing in .env")
    return _client


def _account(resp):
    u = getattr(resp, "usage_metadata", None)
    USAGE["calls"] += 1
    if u:
        USAGE["in"] += u.prompt_token_count or 0
        USAGE["out"] += (u.candidates_token_count or 0) + (getattr(u, "thoughts_token_count", 0) or 0)


def cost_usd(in_tok, out_tok):
    return in_tok / 1e6 * PRICE["in"] + out_tok / 1e6 * PRICE["out"]


def generate_json(contents, schema: type[BaseModel], model: str = LLM_MODEL, temperature: float = 0.1,
                  system: str | None = None, retries: int = 3, thinking: int | None = None) -> BaseModel:
    cfg = types.GenerateContentConfig(response_mime_type="application/json", response_schema=schema,
                                      temperature=temperature, system_instruction=system,
                                      thinking_config=types.ThinkingConfig(thinking_budget=thinking)
                                      if thinking is not None else None)
    for attempt in range(retries):
        try:
            resp = client().models.generate_content(model=model, contents=contents, config=cfg)
            _account(resp)
            return schema.model_validate_json(resp.text)
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))


def generate_text(contents, model: str = LLM_MODEL, temperature: float = 0.2, system: str | None = None) -> str:
    cfg = types.GenerateContentConfig(temperature=temperature, system_instruction=system)
    resp = client().models.generate_content(model=model, contents=contents, config=cfg)
    _account(resp)
    return resp.text.strip()


def audio_part(data: bytes, mime: str = "audio/wav"):
    return types.Part.from_bytes(data=data, mime_type=mime)


def embed(texts: list[str], model: str, task: str) -> list[list[float]]:
    out = []
    for i in range(0, len(texts), 90):
        r = client().models.embed_content(model=model, contents=texts[i:i + 90],
                                          config=types.EmbedContentConfig(task_type=task, output_dimensionality=768))
        out += [e.values for e in r.embeddings]
    return out
