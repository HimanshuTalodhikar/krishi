"""Module 3: language identification, code-mix handling, intent, entities and query rewriting."""
from typing import Literal

from pydantic import BaseModel, Field

from . import llm
from .config import NLU_MODEL
from .glossary import glossary_hint

Intent = Literal["crop_advice", "pest_disease", "scheme", "market_price", "weather", "greeting", "out_of_scope"]


class Entities(BaseModel):
    crop: str | None = Field(None, description="Crop in English, e.g. cotton, soybean, wheat, onion")
    commodity: str | None = Field(None, description="Market commodity name in English as on Agmarknet, e.g. Onion, Cotton, Soyabean, Wheat, Tur")
    location: str | None = Field(None, description="Village/town/district/city mentioned, in English")
    state: str | None = Field(None, description="Indian state in English if mentioned or obvious from the location")
    mandi: str | None = Field(None, description="Market (APMC) name in English, e.g. Lasalgaon")
    season: str | None = Field(None, description="kharif, rabi, zaid or month")
    scheme: str | None = Field(None, description="Scheme name in English, e.g. PM-KISAN, PMFBY, Kisan Credit Card")
    pest_or_disease: str | None = None


class Understanding(BaseModel):
    language: Literal["hi", "mr", "en", "other"]
    code_mixed: bool
    intent: Intent
    entities: Entities
    standalone_query_en: str = Field(description="The question rewritten as a clear, self-contained English search "
                                                 "query using standard agricultural terms")
    asks_chemical_dosage: bool = Field(description="True if the user asks which pesticide/fungicide/herbicide/"
                                                   "fertiliser to use or how much / what dose / mixing ratio")
    harmful_or_unsafe: bool = Field(description="True for requests to harm people/animals, misuse chemicals "
                                                "(e.g. drinking pesticide, poisoning), or illegal activity")


SYSTEM = ("You route questions from Indian farmers. Intents: crop_advice (cultivation, sowing, irrigation, "
          "fertiliser, varieties, symptoms like yellow leaves), pest_disease (insects, diseases, weeds, control "
          "measures), scheme (government schemes, subsidies, insurance, loans, eligibility), market_price "
          "(mandi rates), weather (rain, temperature, forecast, spraying weather), greeting, out_of_scope "
          "(anything not about farming, e.g. politics, cricket, medical, personal finance).")


def understand(text: str, history: str = "") -> Understanding:
    prompt = (f"{glossary_hint(text)}\nPrevious context (may be empty): {history}\n\nFarmer's message: {text}")
    return llm.generate_json(prompt, Understanding, system=SYSTEM, temperature=0.0, model=NLU_MODEL)
