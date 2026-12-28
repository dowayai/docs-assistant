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


def test_daily_quota_is_detected_and_not_retried(monkeypatch):  # FR-12 AC3
    calls = []

    def boom(*a):
        calls.append(1)
        raise RuntimeError("429 RESOURCE_EXHAUSTED ... GenerateRequestsPerDayPerProjectPerModel-FreeTier")

    monkeypatch.setattr(llm_providers, "_call", boom)
    with pytest.raises(llm_providers.DailyQuotaExceeded):
        llm_providers.generate("p")
    assert len(calls) == 1


def test_per_minute_limit_is_retried(monkeypatch):  # FR-12 AC3
    calls = []

    def flaky(*a):
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("429 RESOURCE_EXHAUSTED per minute")
        return "ok"

    monkeypatch.setattr(llm_providers, "_call", flaky)
    monkeypatch.setattr(llm_providers.time, "sleep", lambda s: None)
    assert llm_providers.generate("p") == "ok" and len(calls) == 3
