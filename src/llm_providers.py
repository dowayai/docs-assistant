"""FR-12: wymienny dostawca LLM (wzorzec Strategy). Reszta systemu zna tylko generate()."""
import json
import os
import time
import urllib.request

from src import config


class MissingKey(RuntimeError):
    """Brak klucza API – nie ma sensu ponawiać."""


def is_local() -> bool:
    return config.LLM_PROVIDER == "ollama"


def _ollama(prompt: str, system: str | None, temperature: float, max_tokens: int) -> str:
    body = {"model": config.OLLAMA_MODEL, "prompt": prompt, "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens}}
    if system:
        body["system"] = system
    req = urllib.request.Request(f"{config.OLLAMA_URL}/api/generate",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["response"]


def _gemini(prompt: str, system: str | None, temperature: float, max_tokens: int) -> str:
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
    fn = {"ollama": _ollama, "gemini": _gemini}.get(config.LLM_PROVIDER)
    if fn is None:
        raise ValueError(f"Nieznany LLM_PROVIDER: {config.LLM_PROVIDER!r} (dozwolone: ollama, gemini)")
    for attempt in range(retries):
        try:
            return fn(prompt, system, temperature, max_tokens)
        except MissingKey:
            raise
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** (attempt + 2))  # limity darmowego API: 4 s, 8 s, ...
