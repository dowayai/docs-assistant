"""FR-06, FR-07, FR-10, FR-11, FR-12: prompt, odmowa przy braku podstaw, wywołanie LLM."""
from src import config, llm_providers


def _search(question: str) -> list[dict]:
    from src import store  # leniwy import: testy nie ładują modelu embeddingów
    return store.search(question)


SYSTEM = (
    "Jesteś asystentem do dokumentacji technicznej. Odpowiadaj WYŁĄCZNIE na podstawie podanych "
    "fragmentów (mogą być po angielsku). Odpowiadaj w języku pytania. Po każdym twierdzeniu podaj "
    "numer źródła w nawiasie kwadratowym, np. [1]. Jeśli fragmenty nie zawierają odpowiedzi, "
    f"napisz dokładnie: {config.NO_ANSWER}"
)


def build_prompt(question: str, hits: list[dict]) -> str:
    ctx = "\n\n".join(f"[{i}] ({h['source']}, {h['section']})\n{h['text']}"
                      for i, h in enumerate(hits, 1))
    return f"Fragmenty dokumentacji:\n\n{ctx}\n\nPytanie: {question}"


def call_llm(prompt: str) -> str:
    return llm_providers.generate(prompt, system=SYSTEM)


def answer(question: str, llm=call_llm, gate=None, reranker=None) -> dict:
    """gate(question, hits) -> bool  – własny klasyfikator (FR-10), opcjonalny.
    reranker(question, hits) -> hits – własny reranker (FR-11), opcjonalny."""
    hits = [h for h in _search(question) if h["distance"] <= config.MAX_DISTANCE]
    if reranker and hits:
        hits = reranker(question, hits)
    hits = hits[:config.CONTEXT_K]
    if not hits:  # FR-07: LLM nie jest wywoływany
        return {"answer": config.NO_ANSWER, "sources": [], "refused_by": "no_hits"}
    if gate and not gate(question, hits):
        return {"answer": config.NO_ANSWER, "sources": [], "refused_by": "gate"}
    text = llm(build_prompt(question, hits))
    refused = text.strip().startswith(config.NO_ANSWER[:25])  # model sam uznał, że brak odpowiedzi
    return {"answer": text, "sources": hits, "refused_by": "llm" if refused else None}
