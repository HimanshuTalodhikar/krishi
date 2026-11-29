"""Module 4: translation between the farmer's language and the pipeline language (English), glossary-constrained."""
from . import llm
from .config import LANGS, TRANSLATE_MODEL
from .glossary import glossary_hint


def translate(text: str, src: str, tgt: str, use_glossary: bool = True, model: str = TRANSLATE_MODEL) -> str:
    if src == tgt or not text.strip():
        return text
    hint = glossary_hint(text) if use_glossary else ""
    prompt = (f"{hint}Translate the following {LANGS.get(src, src)} text into simple, spoken-style "
              f"{LANGS.get(tgt, tgt)} that a farmer would understand. Keep every number, unit, phone number, date, product and scheme name exactly; write place names, months and "
              f"number words in the target script (Devanagari for Hindi/Marathi). Output only the translation.\n\n{text}")
    return llm.generate_text(prompt, model=model, temperature=0.0)
