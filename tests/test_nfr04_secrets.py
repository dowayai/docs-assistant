"""NFR-04: klucze i dane użytkowników nie trafiają do repozytorium ani do logów."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".venv", "venv", ".git", "__pycache__", "data", ".pytest_cache", "node_modules"}
KEY = re.compile(r"AIza[0-9A-Za-z_\-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
TEXT = {".py", ".md", ".txt", ".toml", ".json", ".jsonl", ".yml", ".yaml", ".cfg", ".env"}


def _text_files():
    for p in ROOT.rglob("*"):
        if p.is_file() and p.suffix in TEXT and not (set(p.relative_to(ROOT).parts) & SKIP):
            yield p


def test_nfr04_repo_contains_no_api_keys():
    leaks = [str(p.relative_to(ROOT)) for p in _text_files() if KEY.search(p.read_text(encoding="utf-8", errors="ignore"))]
    assert not leaks, f"Możliwy klucz API w plikach: {leaks}"


def test_nfr04_gitignore_protects_secrets():
    lines = {l.strip() for l in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()}
    assert ".env" in lines and ".streamlit/secrets.toml" in lines


def test_nfr04_app_does_not_log_question_text():
    for line in (ROOT / "app.py").read_text(encoding="utf-8").splitlines():
        if "print(" in line:
            assert "{q" not in line and "question" not in line.lower(), line
