"""NFR-04: w trybie lokalnym (ollama) potok nie łączy się z niczym poza pętlą zwrotną."""
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from src import config, llm_providers, rag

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


@pytest.fixture
def fake_ollama(monkeypatch):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            body = json.dumps({"response": "Odpowiedź lokalna [1]."}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "OLLAMA_URL", f"http://127.0.0.1:{srv.server_port}")
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    yield
    srv.shutdown()


def test_nfr04_guard_really_blocks_external(block_external):
    with pytest.raises(OSError):
        socket.create_connection(("93.184.216.34", 80), timeout=1)


def test_nfr04_local_pipeline_makes_only_loopback_connections(block_external, fake_ollama, monkeypatch):
    hit = {"id": "1", "text": "t", "source": "a.md", "section": "S", "distance": 0.1}
    monkeypatch.setattr(rag, "_search", lambda q: [hit])
    res = rag.answer("pytanie?")
    assert res["answer"] == "Odpowiedź lokalna [1]." and res["refused_by"] is None


def test_nfr04_external_provider_is_blocked_in_guarded_run(block_external, monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(config, "gemini_key", lambda: "fake-key")
    pytest.importorskip("google.genai")
    with pytest.raises(Exception):
        llm_providers.generate("pytanie", retries=1)
