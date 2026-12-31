# Lista zadań (powiązana z `02-plan.md` i `01-spec.md`)

Status: ✔ zrobione · ◐ gotowy kod, nie uruchomiono na prawdziwych danych · ☐ do zrobienia

| ID | Zadanie | Wymagania | Plik / wynik | Status |
|---|---|---|---|---|
| T01 | Wczytywanie MD/MDX/TXT/PDF, dzielenie na fragmenty | FR-01, FR-02 | `src/ingest.py` | ✔ |
| T02 | Embeddingi i baza Chroma, wyszukiwanie top-k | FR-03…FR-05 | `src/store.py` | ✔ |
| T03 | Potok RAG, cytowania, odmowa, powód odmowy | FR-06, FR-07 | `src/rag.py` | ✔ |
| T04 | Interfejs Streamlit | FR-08 | `app.py` | ✔ |
| T05 | Warstwa nad Gemini API, klucz z Secrets | FR-12 | `src/llm_providers.py` | ✔ |
| T06 | Demo online ze Streamlit Community Cloud | FR-08, FR-12 | wdrożenie | ✔ |
| T07 | Generowanie pytań PL do korpusu | FR-10, FR-11 | `data/dataset/raw.jsonl` (720 rekordów) | ✔ |
| T08 | Weryfikacja pytań „bez odpowiedzi” | FR-10 | `data/dataset/verified.jsonl` (odrzucono 85) | ✔ |
| T09 | Podział train/val/test po plikach | NFR-05 | `train/val/test.jsonl`, `stats.json` (2888) | ✔ |
| T10 | Baza odniesienia: BM25 vs wektory vs RRF | rozdz. 6 | `eval/results/baseline_val.json` | ✔ |
| T11 | Ręczny zestaw pytań do PDF | FR-03, FR-07 | `scripts/eval_manual.py` | ◐ |
| T12 | Test ochrony kluczy i logów | NFR-04 | `tests/test_nfr04_secrets.py` | ✔ |
| T13 | Klasyfikator bramki „czy fragment odpowiada” | FR-10 | `scripts/train_fr10.py`, `eval/results/fr10_val.json` | ✔ |
| T14 | Reranker (gotowy vs douczony) | FR-11 | `eval/results/reranker_val.json`, `eval/results/reranker_finetune_val.json` | ✔ |
| T15 | Porównanie wariantów generatora (model, liczba fragmentów): jakość i czas | FR-12, PB3 | `eval/results/context_k_ft_val.json` (`CONTEXT_K=5` w `src/config.py`) | ✔ |
| T16 | Ostrzeżenie o PDF ze skanami / obrazami | FR-22 | `src/ingest.py`, `app.py` | ☐ |
| T17 | Logowanie, pamięć czatów, izolacja danych | FR-18…FR-20, NFR-08, NFR-09 | po uzgodnieniu z promotorem | ☐ |
| T18 | Tryb nauki (konspekt, zadania) | FR-13…FR-15 | opcjonalnie | ☐ |
| T19 | Przegląd dokumentacji (luki, niespójności) | nowe FR (do spisania) | opcjonalnie | ☐ |
| T20 | Rozdziały 5–7, macierz śledzenia | PB1…PB4 | dokument pracy, `specs/04-traceability.md` | ◐ |
