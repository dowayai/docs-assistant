"""FR-12: cienka warstwa nad modelem generującym (Gemini API). Reszta systemu zna tylko generate()."""
import time

from src import config


class MissingKey(RuntimeError):
    """Brak klucza API – nie ma sensu ponawiać."""


class DailyQuotaExceeded(RuntimeError):
    """Dzienny limit darmowego API wyczerpany – ponawianie przez kilka godzin nie ma sensu."""


def _is_daily_quota(e: Exception) -> bool:
    m = str(e)
    return "RESOURCE_EXHAUSTED" in m and ("PerDay" in m or "per day" in m.lower())


def _call(prompt: str, system: str | None, temperature: float, max_tokens: int) -> str:
    from google import genai
    from google.genai import types
    key = config.gemini_key()
    if not key:
        raise MissingKey("Brak klucza GEMINI_API_KEY (zmienna środowiska lub Secrets w Streamlit Cloud).")
    client = genai.Client(api_key=key)
    resp = client.models.generate_content(
        model=config.GEMINI_MODEL, contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system, temperature=temperature,
                                           max_output_tokens=max(max_tokens, 2048)))
    return resp.text or ""


def generate(prompt: str, system: str | None = None, temperature: float = 0.2,
             max_tokens: int = 800, retries: int = 3) -> str:
    for attempt in range(retries):
        try:
            return _call(prompt, system, temperature, max_tokens)
        except MissingKey:
            raise
        except Exception as e:
            if _is_daily_quota(e):
                raise DailyQuotaExceeded(
                    "Dzienny limit zapytań do API Gemini został wyczerpany (limit liczony na projekt i model). "
                    "Poczekaj na reset albo ustaw inny model w GEMINI_MODEL.") from e
            if attempt == retries - 1:
                raise
            time.sleep(2 ** (attempt + 2))  # limity darmowego API: 4 s, 8 s, ...
