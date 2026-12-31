# Lista zmian (po kolei) – co dodawano i w jakich plikach

Przy każdej aktualizacji dopisuję tu wpis. Po skopiowaniu plików do repozytorium `git status` pokazuje to samo, co lista poniżej.

- **U1** – szkielet: `specs/` (zasady, specyfikacja v0.1), `src/` (ingest, store, rag, config), `app.py`, `tests/`.
- **U2** – specyfikacja v0.2 (`specs/01-spec.md`), wymienny LLM (`src/llm_providers.py`), MDX w `src/ingest.py`, skrypty zbioru danych (`src/dataset.py`, `scripts/build_dataset.py`, `scripts/fetch_corpus.py`), `app.py` po polsku.
- **U3** – własny BM25 (`src/bm25.py`), metryki (`src/metrics.py`), ewaluacja bazowa (`scripts/eval_retrieval.py`).
- **U4** – nowe cięcie tekstu (bloki kodu), poprawiony prompt pytań, weryfikacja pytań „bez odpowiedzi” (`verify` w `scripts/build_dataset.py`, `src/dataset.py`).
- **U5** – PDF: numer strony zamiast „(początek)”, usuwanie powtarzających się nagłówków, cięcie na granicy słowa (`src/ingest.py`); ręczny zestaw pytań (`eval/manual_idanrv.jsonl`, `scripts/eval_manual.py`); powód odmowy `refused_by` (`src/rag.py`, `app.py`).
- **U6** – usunięto oceny odpowiedzi z interfejsu (`app.py`); szkic specyfikacji v0.3 (`specs/01-spec.md`, `specs/CHANGELOG.md`).
- **U7** – klucz API także ze Streamlit Secrets, komunikat o braku klucza (`src/config.py`, `src/llm_providers.py`, `app.py`, `tests/test_config_secrets.py`).
- **U8** – plan techniczny i lista zadań SDD (`specs/02-plan.md`, `specs/03-tasks.md`), generator macierzy śledzenia (`scripts/traceability.py`, wynik `specs/04-traceability.md`), test prywatności trybu lokalnego NFR-04 (`tests/test_nfr04_privacy.py`).
- **U9** – zbiór danych: pauza po błędzie API, odmowa mieszania starego i nowego podziału, usuwanie prawie identycznych pytań, synchronizacja indeksu Chroma (`src/dataset.py`, `src/store.py`, `scripts/build_dataset.py`, `scripts/eval_retrieval.py`, testy).
- **U10** – usunięto Ollama i `LLM_PROVIDER` (`src/config.py`, `src/llm_providers.py`, `app.py`, `README.md`, `specs/*`); nowy test ochrony kluczy `tests/test_nfr04_secrets.py`; usunięty `tests/test_nfr04_privacy.py`.
- **U11** – dzienny limit API: skrypty zatrzymują się z czytelnym komunikatem zamiast kręcić się godzinami, aplikacja pokazuje przyjazny komunikat (`src/llm_providers.py`, `src/dataset.py`, `scripts/build_dataset.py`, `app.py`, testy).
- **U12** – zmiana domyślnego modelu na `gemini-3.5-flash-lite` (`src/config.py`, commit `b1b916f`); usunięcie `data/dataset/raw.jsonl` z `.gitignore`; aktualizacja `specs/01-spec.md` (NFR-04: wysyłka fragmentów do Gemini API; liczby zbioru i baseline), `specs/03-tasks.md` (T07–T10 -> ✔), `specs/CHANGELOG.md` oraz `specs/04-traceability.md`; dodanie `data/dataset/*` i `eval/results/baseline_val.json`.
- **U13** – dodanie źródła korpusu Chroma (commit `de23e66316`, 132 plików) i licencji Apache-2.0 do `README.md`; zapis wyników doboru wag RRF na `val` (`eval/results/rrf_weights_val.json`: `0.2:0.8` -> MRR 0.677 vs vector 0.649, znakowy test p=0.0096).
- **U14** – konfiguracja robocza RRF `0.2:0.8`, `TOP_K=20` (sprawdzono 8 vs 10 vs 20 na `val`), `USE_RERANKER=0`, sortowanie remisów po `id` (`src/metrics.py`, `src/store.py`), testy w `tests/test_bm25_metrics.py`, `models/` i `data/finetune/` w `.gitignore`, aktualizacja `specs/*` (w tym `T14 -> ◐`) i zapis `eval/results/reranker_val.json`.
- **U15** – skrypty i wyniki douczenia rerankera FR-11 (`scripts/prepare_reranker_data.py`, `scripts/train_reranker.py`, `eval/requirements_colab.txt`, `eval/results/reranker_finetune_val.json`, `eval/results/val_reranker_ranks.json`), aktualizacja `specs/*` (`T14 -> ✔`); wagi poza Git (Google Drive).
- **U16** – FR-10 (`scripts/prepare_fr10_features.py`, `scripts/train_fr10.py`, `eval/results/fr10_val.json`) i `CONTEXT_K=3 vs 5` (`scripts/eval_context_k.py`, `eval/results/context_k_ft_val.json`), `specs/*` (`T13 -> ✔`, `T15 -> ◐`).
