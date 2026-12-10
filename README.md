# Archiwista – asystent dokumentacji technicznej (RAG + Spec-Driven Development)

Kolejność pracy: `specs/` → plan/zadania → `src/` → `tests/` + `eval/`.

## Instalacja
    python -m venv .venv
    .venv\Scripts\activate          # Linux/Mac: source .venv/bin/activate
    pip install -r requirements.txt
    pytest

## Korpus i zbiór danych
    python -m scripts.fetch_corpus                         # dokumentacja Chroma -> data/docs/chroma
    # tryb demo (API):  set LLM_PROVIDER=gemini  oraz  set GEMINI_API_KEY=...
    # tryb lokalny:     ollama pull qwen2.5:7b   (LLM_PROVIDER=ollama to wartość domyślna)
    python -m scripts.build_dataset generate --limit 20    # próba na 20 fragmentach
    python -m scripts.build_dataset generate --sleep 4     # pełna generacja (wznawialna)
    python -m scripts.build_dataset split                  # train/val/test po plikach

## Uruchomienie aplikacji
    streamlit run app.py

Uwaga: przy pierwszym uruchomieniu model embeddingów jest pobierany z Hugging Face (potrzebny internet).
Nazwa modelu Gemini (`GEMINI_MODEL`) i Ollama (`OLLAMA_MODEL`) jest konfigurowalna – sprawdź aktualne nazwy.

## Metryki bazowe (po wygenerowaniu zbioru danych)
    python -m scripts.eval_retrieval --split val           # BM25 vs wektory vs RRF + kalibracja progu
    # wynik: eval/results/baseline_val.json (test uruchamiamy dopiero na końcu: --split test)
