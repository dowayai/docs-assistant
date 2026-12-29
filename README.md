# Archiwista – asystent dokumentacji technicznej (RAG + Spec-Driven Development)

Kolejność pracy: `specs/` → plan/zadania → `src/` → `tests/` + `eval/`.

## Instalacja
    python -m venv .venv
    .venv\Scripts\activate          # Linux/Mac: source .venv/bin/activate
    pip install -r requirements.txt
    pytest

## Korpus i zbiór danych
    python -m scripts.fetch_corpus                         # dokumentacja Chroma -> data/docs/chroma
    # klucz API Gemini: PowerShell:  $env:GEMINI_API_KEY="PASTE_KEY_HERE"   (na Streamlit Cloud: Settings -> Secrets)
    python -m scripts.build_dataset generate --limit 20    # próba na 20 fragmentach
    python -m scripts.build_dataset generate --sleep 4     # pełna generacja (wznawialna)
    python -m scripts.build_dataset split                  # train/val/test po plikach

## Uruchomienie aplikacji
    streamlit run app.py

Uwaga: przy pierwszym uruchomieniu model embeddingów jest pobierany z Hugging Face (potrzebny internet).
Nazwa modelu Gemini (`GEMINI_MODEL`) jest konfigurowalna – sprawdź aktualne nazwy. Klucza API nigdy nie wpisuj do kodu ani do repozytorium.

## Metryki bazowe (po wygenerowaniu zbioru danych)
    python -m scripts.eval_retrieval --split val           # BM25 vs wektory vs RRF + kalibracja progu
    # wynik: eval/results/baseline_val.json (test uruchamiamy dopiero na końcu: --split test)

## Źródło danych i licencja
Zbiór danych (`data/dataset/{raw,verified,train,val,test}.jsonl`) zawiera fragmenty publicznej dokumentacji **Chroma**:
- **Repozytorium źródłowe:** https://github.com/chroma-core/chroma (katalogi `docs/mintlify/{docs,guides,reference,cloud,integrations}`, pobrane przez `scripts/fetch_corpus.py`)
- **Wersja (commit):** `de23e66316caa9edbc571427c9d9e617a8abf458` (liczba plików: 132)
- **Licencja źródła:** Apache-2.0 (https://www.apache.org/licenses/LICENSE-2.0)
- **Wprowadzone zmiany:** usunięcie front matter i znaczników JSX, podział na fragmenty (`src/ingest.py`), wygenerowanie oraz weryfikacja pytań po polsku przez API Google Gemini (`scripts/build_dataset.py`).

Wersja demo wysyła pytania i pobrane fragmenty dokumentów do zewnętrznego API Google Gemini – należy używać wyłącznie dokumentów publicznych.
