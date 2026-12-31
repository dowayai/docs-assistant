# Macierz śledzenia (generowana: `python -m scripts.traceability`)

| Wymaganie | Priorytet | Weryfikacja w specyfikacji | Stan |
|---|---|---|---|
| FR-01 | MUST | tests/test_ingest.py | test: test_ingest.py |
| FR-02 | MUST | tests/test_ingest.py | test: test_ingest.py |
| FR-03 | MUST | eval/ (Recall@k PL→EN) | eval/ręcznie (do wykonania) |
| FR-04 | MUST | ręczny scenariusz, smoke test | eval/ręcznie (do wykonania) |
| FR-05 | MUST | eval/ (Recall@k, MRR) | eval/ręcznie (do wykonania) |
| FR-06 | MUST | eval/ (poprawność cytowań) | test: test_rag.py |
| FR-07 | MUST | tests/test_rag.py, eval/ | test: test_rag.py |
| FR-08 | MUST | scenariusz ręczny | eval/ręcznie (do wykonania) |
| FR-09 | – | – | usunięte |
| FR-10 | MUST | scripts/prepare_fr10_features.py, scripts/train_fr10.py | `eval/results/fr10_val.json` (T13 ✔, val) |
| FR-11 | MUST | eval/ | eval/ręcznie (do wykonania) |
| FR-12 | MUST | tests/test_config_secrets.py, scripts/eval_context_k.py | test: test_config_secrets.py; `eval/results/context_k_ft_val.json` (T15 ◐) |
| FR-13 | SHOULD | scenariusz ręczny | eval/ręcznie (do wykonania) |
| FR-14 | SHOULD | tests, ocena ręczna | BRAK weryfikacji |
| FR-15 | SHOULD | tests, ocena ręczna | BRAK weryfikacji |
| FR-16 | COULD | ręczny scenariusz | eval/ręcznie (do wykonania) |
| FR-17 | COULD | eval/ | eval/ręcznie (do wykonania) |
| NFR-01 | – | NFR-01: parametry (modele, k, progi, dostawca LLM) konfigurowalne bez zmiany kodu. | BRAK weryfikacji |
| NFR-02 | – | NFR-02: ponowna indeksacja tych samych plików nie duplikuje fragmentów. | BRAK weryfikacji |
| NFR-03 | – | NFR-03: odpowiedź na pytanie w rozsądnym czasie; czas jest mierzony (NFR-07). | BRAK weryfikacji |
| NFR-04 | MUST | **NFR-04 (ochrona kluczy i danych):** klucze API wyłącznie w zmiennych środowiska lub Stre | test: test_nfr04_secrets.py |
| NFR-05 | – | NFR-05: powtarzalność eksperymentów – stałe ziarno, podział zbioru danych **po dokumentach | BRAK weryfikacji |
| NFR-06 | – | NFR-06: scenariusz PL → EN działa i jest mierzony osobno. | eval/ręcznie (do wykonania) |
| NFR-07 | – | NFR-07: czas odpowiedzi i liczba źródeł logowane do analizy (rozdz. 6). | BRAK weryfikacji |
| FR-18 | SHOULD | test jednostkowy logiki ról, scenariusz ręczny | eval/ręcznie (do wykonania) |
| FR-19 | SHOULD | scenariusz ręczny | eval/ręcznie (do wykonania) |
| FR-20 | MUST (jeśli FR-18) | testy automatyczne izolacji | BRAK weryfikacji |
| FR-21 | COULD | scenariusz ręczny, eval/ | eval/ręcznie (do wykonania) |
| FR-22 | SHOULD | test na PDF ze skanem | BRAK weryfikacji |
| FR-23 | COULD | – | BRAK weryfikacji |
| NFR-08 | MUST (jeśli FR-18) | testy, przegląd kodu | eval/ręcznie (do wykonania) |
| NFR-09 | MUST (jeśli FR-18) | przegląd, scenariusz ręczny | eval/ręcznie (do wykonania) |
