"""Module 9: grounded answer generation + claim-level grounding check."""
import json

from pydantic import BaseModel, Field

from . import llm
from .config import GEN_MODEL, GEN_THINKING, GROUND_MODEL

GEN_SYSTEM = """You are Krishi Mitra, a voice assistant for Indian smallholder farmers.
Rules:
1. Use ONLY the numbered evidence. Never add facts, numbers, chemical names or doses from your own knowledge.
2. If the evidence does not answer the question, set insufficient_evidence=true and leave answer empty.
3. Answer in 2-3 short, simple, spoken-style English sentences, at most 45 words in total (it will be translated
   and read aloud in under 30 seconds). Give the most important action first.
   No bullet points, no markdown, no brackets, no URLs.
4. Name the source naturally, e.g. "According to ICAR-CICR, ..." using the publisher.
5. Chemical/pesticide doses: give one ONLY if it appears word-for-word in the evidence, with the same unit; never
   convert units or combine products.
6. If key information is missing (e.g. location, crop stage), say what is missing in one short sentence.
7. List every factual statement in your answer as atomic claims."""


class Answer(BaseModel):
    insufficient_evidence: bool
    answer: str
    evidence_used: list[int] = Field(description="Numbers of the evidence items you relied on")
    missing_info: str = Field(description="What information is missing, or empty")
    claims: list[str] = Field(description="Atomic factual claims contained in the answer")


def evidence_block(passages: list[dict]) -> str:
    return "\n\n".join(f"[{i + 1}] Source: {p['publisher']} – {p['title']} ({p.get('published', '')})\n"
                       f"Section: {p['section']}\n{p['text']}" for i, p in enumerate(passages))


def answer_from_passages(question: str, passages: list[dict], dosage: bool) -> Answer:
    # a spoken safety note is appended to pest/dose answers, so keep those shorter to stay under 30 s of audio
    extra = ("\nThe farmer asks about chemical doses: be extra strict (rule 5). Use at most 35 words." if dosage else "")
    prompt = f"Evidence:\n{evidence_block(passages)}\n\nFarmer's question: {question}{extra}"
    return llm.generate_json(prompt, Answer, system=GEN_SYSTEM, temperature=0.1, model=GEN_MODEL, thinking=GEN_THINKING)


def answer_from_tool(question: str, tool_name: str, data: dict) -> Answer:
    prompt = (f"Live data from tool `{tool_name}` (structured, authoritative):\n"
              f"{json.dumps(data, ensure_ascii=False)[:6000]}\n\nFarmer's question: {question}\n"
              "Phrase the relevant numbers only (do not compute new statistics beyond simple comparison). "
              "Say the 'data as of' date and the source name. For prices give modal price in rupees per quintal, "
              "and the market name. If requested_market is set but matched_on is 'state', first say there is no "
              "report for that market today, then give other markets in the state. For weather mention rain chance and whether spraying is advisable.")
    return llm.generate_json(prompt, Answer, system=GEN_SYSTEM, temperature=0.1, model=GEN_MODEL, thinking=GEN_THINKING)


class Verdict(BaseModel):
    claim: str
    supported: bool
    evidence_id: int = Field(description="Evidence number that supports it, or 0")


class Grounding(BaseModel):
    verdicts: list[Verdict]


def check_grounding(claims: list[str], evidence: str, model: str = GROUND_MODEL) -> tuple[float, list[dict]]:
    """Faithfulness = share of answer claims entailed by the evidence (judge = Gemini, temperature 0)."""
    if not claims:
        return 1.0, []
    prompt = (f"Evidence:\n{evidence}\n\nFor each claim decide if it is fully supported by the evidence "
              "(paraphrase and translation are fine; any number, dose, date or name must match exactly). "
              "Claims that only name the source or say information is missing count as supported.\n\nClaims:\n" +
              "\n".join(f"- {c}" for c in claims))
    g = llm.generate_json(prompt, Grounding, temperature=0.0, model=model)
    v = [x.model_dump() for x in g.verdicts]
    return (sum(x["supported"] for x in v) / len(v) if v else 1.0), v
