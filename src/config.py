"""Konfiguracja (NFR-01). Wartości można nadpisać zmiennymi środowiska."""
import os


def _get(name: str, default: str | None = None) -> str | None:
    """Zmienna środowiska, a jeśli jej brak – Streamlit Secrets (klucz na górnym poziomie)."""
    v = os.getenv(name)
    if v:
        return v
    try:
        import streamlit as st
        return str(st.secrets[name]) if name in st.secrets else default
    except Exception:  # brak pliku secrets / poza Streamlit
        return default


def gemini_key() -> str | None:
    return _get("GEMINI_API_KEY") or _get("GOOGLE_API_KEY")


EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
CHROMA_DIR = os.getenv("CHROMA_DIR", "data/chroma")
COLLECTION = os.getenv("COLLECTION", "docs")
CHUNK_MAX_CHARS = int(os.getenv("CHUNK_MAX_CHARS", "1200"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))
TOP_K = int(os.getenv("TOP_K", "20"))             # kandydaci z wyszukiwania (val: 20 > 10 > 8)
CONTEXT_K = int(os.getenv("CONTEXT_K", "3"))      # ile fragmentów trafia do promptu
MAX_DISTANCE = float(os.getenv("MAX_DISTANCE", "0.45"))  # odległość kosinusowa; do kalibracji w eval/
RRF_W_BM25 = float(os.getenv("RRF_W_BM25", "0.2"))      # waga BM25 w fuzji RRF (val: 0.2:0.8)
RRF_W_VECTOR = float(os.getenv("RRF_W_VECTOR", "0.8"))  # waga wyszukiwania wektorowego w fuzji RRF
RRF_K = int(os.getenv("RRF_K", "60"))                   # stała wygładzająca RRF
USE_RERANKER = os.getenv("USE_RERANKER", "0").lower() in {"1", "true", "yes"}  # w demo wył. (RAM +786 MB)
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")

GEMINI_MODEL = _get("GEMINI_MODEL", "gemini-3.5-flash-lite")  # sprawdź aktualną nazwę w dokumentacji Gemini

NO_ANSWER = "Nie znalazłem odpowiedzi w dostarczonej dokumentacji."
