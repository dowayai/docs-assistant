"""Dostawca LLM oparty wyłącznie na Google Gemini z automatycznym przełączaniem modeli."""
import time

from src import config

GEMINI_FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
]


class MissingKey(RuntimeError):
    """Brak klucza API – nie ma sensu ponawiać."""


def _is_retryable_model_error(err: Exception) -> bool:
    code = getattr(err, "code", None)
    if code in (404, 429, 503):
        return True
    msg = str(err)
    return any(token in msg for token in ("404", "NOT_FOUND", "429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE"))


def _gemini(prompt: str, system: str | None, temperature: float, max_tokens: int) -> str:
    from google import genai
    from google.genai import types

    key = config.gemini_key()
    if not key:
        raise MissingKey("Brak klucza GEMINI_API_KEY (zmienna środowiska lub Secrets w Streamlit Cloud).")

    client = genai.Client(api_key=key)
    models_to_try = list(dict.fromkeys([config.GEMINI_MODEL, *GEMINI_FALLBACK_MODELS]))
    last_err: Exception | None = None

    for model_name in models_to_try:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=temperature,
                    max_output_tokens=max(max_tokens, 2048),
                ),
            )
            return resp.text or ""
        except Exception as err:
            last_err = err
            if _is_retryable_model_error(err):
                continue
            raise

    assert last_err is not None
    raise last_err


def generate(
    prompt: str,
    system: str | None = None,
    temperature: float = 0.2,
    max_tokens: int = 800,
    retries: int = 3,
) -> str:
    for attempt in range(retries):
        try:
            return _gemini(prompt, system, temperature, max_tokens)
        except MissingKey:
            raise
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** (attempt + 2))