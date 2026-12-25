"""NFR-04: blokada połączeń zewnętrznych (bez trybu lokalnego Ollama — tylko Gemini API)."""
import socket

import pytest

from src import config, llm_providers

LOOPBACK = {"127.0.0.1", "::1", "localhost"}


@pytest.fixture
def block_external(monkeypatch):
    real_connect = socket.socket.connect

    def guarded(self, address, *a, **k):
        host = address[0] if isinstance(address, tuple) else address
        if host not in LOOPBACK:
            raise OSError(f"NFR-04: zablokowano połączenie zewnętrzne z {host}")
        return real_connect(self, address, *a, **k)

    monkeypatch.setattr(socket.socket, "connect", guarded)


def test_nfr04_guard_really_blocks_external(block_external):
    with pytest.raises(OSError):
        socket.create_connection(("93.184.216.34", 80), timeout=1)


def test_nfr04_external_provider_is_blocked_in_guarded_run(block_external, monkeypatch):
    monkeypatch.setattr(config, "gemini_key", lambda: "fake-key")
    pytest.importorskip("google.genai")
    with pytest.raises(Exception) as exc_info:
        llm_providers.generate("pytanie", retries=1)
    assert not isinstance(exc_info.value, (TypeError, AttributeError, llm_providers.MissingKey))