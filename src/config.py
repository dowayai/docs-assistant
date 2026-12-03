"""Konfiguracja (NFR-01). Wartości można nadpisać zmiennymi środowiska."""
import os

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
CHROMA_DIR = os.getenv("CHROMA_DIR", "data/chroma")
COLLECTION = os.getenv("COLLECTION", "docs")
CHUNK_MAX_CHARS = int(os.getenv("CHUNK_MAX_CHARS", "1200"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))
TOP_K = int(os.getenv("TOP_K", "8"))              # kandydaci z wyszukiwania wektorowego
CONTEXT_K = int(os.getenv("CONTEXT_K", "3"))      # ile fragmentów trafia do promptu
MAX_DISTANCE = float(os.getenv("MAX_DISTANCE", "0.45"))  # odległość kosinusowa; do kalibracji w eval/
FEEDBACK_PATH = os.getenv("FEEDBACK_PATH", "data/feedback.jsonl")

# Dostawca LLM (FR-12): "ollama" = lokalnie (tryb on-premise), "gemini" = API (tryb demo)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")  # sprawdź aktualną nazwę w dokumentacji Gemini

NO_ANSWER = "Nie znalazłem odpowiedzi w dostarczonej dokumentacji."
