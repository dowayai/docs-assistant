import pytest

from src import config, llm_providers


# FR-12 AC2: brak klucza daje czytelny komunikat bez ponawiania
def test_key_from_environment(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "abc")
    assert config.gemini_key() == "abc"


def test_missing_key_fails_fast_without_retries(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    pytest.importorskip("google.genai")
    with pytest.raises(llm_providers.MissingKey):
        llm_providers.generate("pytanie")
