# Specyfikacja v0.3 (szkic) – Archiwista (asystent dokumentacji technicznej)

Priorytety: MUST – rdzeń pracy, SHOULD – planowane, COULD – jeśli starczy czasu.

## Użytkownicy i scenariusze
- U1: inżynier szuka odpowiedzi w obszernej dokumentacji technicznej (tryb „Technical").
- U2: nowa osoba w zespole uczy się materiału (tryb „Learning").
- U3: zespół firmy korzysta ze wspólnej instancji w sieci, z własnymi dokumentami i historią rozmów (po wdrożeniu FR-18…FR-20).

## Korpus referencyjny
Dokumentacja Chroma (angielska, Markdown/MDX, licencja Apache-2.0), pobierana `scripts/fetch_corpus.py` z zapisem wersji (commit). Pytania użytkownika: po polsku (scenariusz PL → EN), dopuszczalnie po angielsku.

## Wymagania funkcjonalne
| ID | Pri. | Wymaganie | Kryteria akceptacji (AC) | Weryfikacja |
|---|---|---|---|---|
| FR-01 | MUST | Indeksacja dokumentów MD, MDX, TXT, PDF | AC1: obsługiwany plik trafia do indeksu (MDX bez znaczników JSX i front matter); AC2: nieobsługiwany format → czytelny błąd | tests/test_ingest.py |
| FR-02 | MUST | Podział na fragmenty z zachowaniem struktury | AC1: fragment ≤ `CHUNK_MAX_CHARS`; AC2: metadane `source`, `section`; AC3: `#` w bloku kodu nie jest nagłówkiem; AC4: dla PDF sekcją jest numer strony, a powtarzające się nagłówki stron są usuwane; AC5: tekst nie jest cięty w środku słowa | tests/test_ingest.py |
| FR-03 | MUST | Embeddingi wielojęzyczne | AC1: ten sam model dla dokumentów i pytań; AC2: pytanie PL znajduje fragment EN | eval/ (Recall@k PL→EN) |
| FR-04 | MUST | Baza wektorowa z metadanymi | AC1: indeks dostępny po restarcie; AC2: ponowna indeksacja nie duplikuje (NFR-02) | ręczny scenariusz, smoke test |
| FR-05 | MUST | Wyszukiwanie top-k | AC1: ≤ k fragmentów z odległością i metadanymi | eval/ (Recall@k, MRR) |
| FR-06 | MUST | Odpowiedź LLM z cytowaniem | AC1: odpowiedź zawiera odwołania [n] do podanych fragmentów | eval/ (poprawność cytowań) |
| FR-07 | MUST | Odmowa przy braku podstaw | AC1: brak fragmentów lub odrzucenie przez bramkę → stała odpowiedź, LLM nie jest wywoływany | tests/test_rag.py, eval/ |
| FR-08 | MUST | Interfejs Streamlit | AC1: źródła widoczne z odpowiedzią; AC2: widoczne ostrzeżenie, że pytania i fragmenty trafiają do zewnętrznego API | scenariusz ręczny |
| FR-09 | – | ~~Ocena odpowiedzi przez użytkownika~~ – usunięte w v0.3 (patrz CHANGELOG) | – | – |
| FR-10 | MUST | **Własny klasyfikator „czy fragment odpowiada na pytanie"** (bramka) – model wytrenowany w projekcie, wejście: (pytanie, najlepszy fragment) | AC1: raport Accuracy/Precision/Recall/F1 na zbiorze testowym; AC2: porównanie z samym progiem odległości (`MAX_DISTANCE`) | eval/ |
| FR-11 | MUST | **Własny reranker** – douczony cross-encoder przestawiający kandydatów z wyszukiwania | AC1: MRR i Hit@1/@3 dla: bez rerankera, gotowy reranker, douczony | eval/ |
| FR-12 | MUST | Cienka warstwa nad modelem generującym (Gemini API) | AC1: model zmienia się konfiguracją (`GEMINI_MODEL`) bez zmian w logice; AC2: brak klucza daje czytelny komunikat bez ponawiania; AC3: błędy limitu są ponawiane z pauzą | tests/test_config_secrets.py, eval/ |
| FR-13 | SHOULD | Przełącznik trybów Technical / Learning w UI | AC1: oba tryby dostępne z paska bocznego | scenariusz ręczny |
| FR-14 | SHOULD | Tryb Learning: konspekt sekcji (TextRank) | AC1: 3–5 zdań z sekcji wybranych algorytmem ekstrakcyjnym | tests, ocena ręczna |
| FR-15 | SHOULD | Tryb Learning: zadania do samosprawdzenia (cloze, pytania) | AC1: zadanie ma poprawną odpowiedź wynikającą z tekstu i natychmiastowe sprawdzenie | tests, ocena ręczna |
| FR-16 | COULD | Automatyczna kategoryzacja fragmentów i filtr w UI | AC1: fragment ma kategorię; filtr zawęża wyszukiwanie | ręczny scenariusz |
| FR-17 | COULD | Ekstrakcyjne QA (wskazanie fragmentu odpowiedzi) | AC1: raport EM i token-F1 | eval/ |

## Wymagania niefunkcjonalne
- NFR-01: parametry (modele, k, progi, dostawca LLM) konfigurowalne bez zmiany kodu.
- NFR-02: ponowna indeksacja tych samych plików nie duplikuje fragmentów.
- NFR-03: odpowiedź na pytanie w rozsądnym czasie; czas jest mierzony (NFR-07).
- **NFR-04 (ochrona kluczy i danych):** klucze API wyłącznie w zmiennych środowiska lub Streamlit Secrets; repozytorium nie zawiera kluczy; `.gitignore` chroni sekrety i dane lokalne; treści pytań nie trafiają do logów serwera. Treści pytań i pobrane fragmenty dokumentów są wysyłane do zewnętrznego API Google Gemini (brak trybu lokalnego/on-premise) – w wersji demo należy używać wyłącznie dokumentów publicznych. AC: testy `tests/test_nfr04_secrets.py` (skan repozytorium, `.gitignore`, logi).
- NFR-05: powtarzalność eksperymentów – stałe ziarno, podział zbioru danych **po dokumentach** (bez przecieku train/test), zapisana wersja korpusu i bibliotek.
- NFR-06: scenariusz PL → EN działa i jest mierzony osobno.
- NFR-07: czas odpowiedzi i liczba źródeł logowane do analizy (rozdz. 6).

## Zbiór danych (rozdz. 6)
Pytania PL generowane półautomatycznie (LLM) z fragmentów EN: 3 odpowiadalne + 1 „z tej dziedziny, bez odpowiedzi" na fragment, plus pytania spoza dziedziny. Podział train/val/test po plikach (70/15/15). Ręczna weryfikacja 100–150 rekordów (w tym pytań „bez odpowiedzi", które mogą jednak mieć odpowiedź w innym fragmencie korpusu). Formaty: `data/dataset/{raw,verified,train,val,test}.jsonl`, `stats.json`. Stan faktyczny (2026-12): 720 rekordów (`raw.jsonl`, 716 unikalnych `chunk_id` – duplikaty wyłącznie w `chroma/integrations/frameworks/google-adk.mdx`, brak przecieku między podziałami), odrzucono 85 pytań „bez odpowiedzi” (`verify`), usunięto 27 prawie identycznych pytań; podział po plikach: `train` 2159 (74,8%), `val` 279 (9,7%), `test` 450 (15,6%), łącznie 2888 wierszy. Baseline na `val` (`eval/results/baseline_val.json`): BM25 MRR 0.491, vector MRR 0.649, rrf MRR 0.629; najlepszy próg odległości 0.22 (F1=0.869 vs 0.847 dla „zawsze odpowiadaj”, `MAX_DISTANCE` pozostaje 0.45 jako punkt odniesienia dla FR-10). Wykryto poprawę na `val` dla ważonego RRF `0.2:0.8` (`eval/results/rrf_weights_val.json`, top-10: MRR 0.677, Hit@1 0.595 [122], Hit@3 0.756 [155], Hit@5 0.810 [166]; płaskie plateau wag 0.2–0.4); istotność statystyczna będzie weryfikowana raz na `test`. Porównanie `TOP_K` (RRF `0.2:0.8`, `val`): `8` -> MRR 0.683 (Hit@3 154), `10` -> 0.677 (155), `20` -> 0.697 (157, Hit@10 176; `neg<=0.45`: 74/74 dla wszystkich), ustawiono `TOP_K=20`. Ograniczenie zbioru: 8 grup identycznych tekstów pod różnymi `id` (22 fragmenty; 2/205 gold w `val`, 16/1613 w `train`), co może nieznacznie zaniżać metryki; planowana jest też ręczna kontrola 30–50 próbek. Gotowy reranker `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (`eval/results/reranker_val.json`, CPU, porównanie na tej samej puli kandydatów): top-10 RRF -> rerank: MRR 0.677 -> 0.720, Hit@3 155 -> 163 (+8, 546 ms med.); top-20 RRF -> rerank: MRR 0.697 -> 0.729, Hit@3 157 -> 164 (+7, 1230 ms med.). Zysk na Hit@3 na `val` nie jest jeszcze statystycznie rozstrzygający. W demo `USE_RERANKER` domyślnie wyłączone z powodu narzutu RAM (+786 MB, 2089.7 MB RSS na Windows). Douczony reranker (Colab T4, `scripts/train_reranker.py`, `eval/results/reranker_finetune_val.json`, 8065 par z `train`, 12 kopii gold wykluczonych z negatywów, `lr` in {1e-5, 2e-5, 3e-5} x 3 epoki, `BCEWithLogitsLoss`): najlepszy wg MRR na top-20 to `lr=3e-5, ep3` (top-10: MRR 0.720 -> 0.735, Hit@3 163 -> 166; top-20: MRR 0.729 -> 0.744, Hit@1 132 -> 136, Hit@3 164 -> 168, Hit@5 174 -> 176, Hit@10 179 -> 180 [pułap puli]). Poprawa względem bazy na `val` nieistotna statystycznie (top-20: Hit@3 +8/-4, p=0.388; MRR znakowy +33/-22, p=0.177; wybór 1 z 9 punktów na `val`); końcowa weryfikacja raz na `test`. Uwaga (powtarzalność): w `fp16` ostrzeżenie `lr_scheduler.step()` przed `optimizer.step()` po pominięciu kroku przez `GradScaler`; wagi poza Git (Google Drive). Bramka FR-10 (`scripts/prepare_fr10_features.py`, `scripts/train_fr10.py`, `eval/results/fr10_val.json`, `GroupKFold` po `source`, bez `test.jsonl`): 29 cech (`hgb`, `macro_f1`, thr=0.70): ROC-AUC 0.839, PR-AUC 0.929, P=0.848, R=0.815, F1=0.831, macroF1=0.697 (`off_topic` 15/18, `same_topic` 29/56). Z 7 cechami bazowego `mmarco-mMiniLMv2-L12-H384-v1` (Colab T4, 36 cech): `hgb` (`macro_f1`, thr=0.62): ROC-AUC 0.924, PR-AUC 0.973, P=0.903, R=0.863, F1=0.883, macroF1=0.792 (`off_topic` 18/18, `same_topic` 37/56; `f1`, thr=0.45: P=0.866, R=0.917, F1=0.891, macroF1=0.776). `CONTEXT_K=3 vs 5` (`scripts/eval_context_k.py`, `eval/results/context_k_ft_val.json`, `ft_top20`, `gemini-3.5-flash-lite`, n=14): `pos_4_5` (n=8): `k=3` -> 5/8 odmów, 0/8 cyt. gold; `k=5` -> 0/8 odmów, 7/8 cyt. gold.

## Poza zakresem v0.2
HTML, OCR skanów PDF, trenowanie własnego generatywnego LLM. (Ważone wyszukiwanie hybrydowe RRF `0.2:0.8` BM25 + wektory przyjęto jako konfigurację roboczą po wynikach na `val`.)

## Rozszerzenia v0.3 (szkic – do uzgodnienia z promotorem; realizowane po rdzeniu: FR-10, FR-11, rozdz. 6)
| ID | Pri. | Wymaganie | Kryteria akceptacji (AC) | Weryfikacja |
|---|---|---|---|---|
| FR-18 | SHOULD | Logowanie: tryb gościa lub konto Google (OIDC); jeden administrator wskazany w konfiguracji | AC1: gość korzysta bez zapisu historii; AC2: użytkownik Google ma własne konto; AC3: rola administratora zależy od adresu e-mail z listy w sekretach | test jednostkowy logiki ról, scenariusz ręczny |
| FR-19 | SHOULD | Pamięć czatów dla zalogowanych użytkowników | AC1: historia przetrwa wylogowanie i restart aplikacji (wymaga zewnętrznej bazy w chmurze, np. Supabase – do zweryfikowania limitów darmowego planu); AC2: użytkownik może usunąć swoją historię | scenariusz ręczny |
| FR-20 | MUST (jeśli FR-18) | Izolacja danych użytkowników | AC1: dokumenty i historia przypisane do użytkownika; AC2: użytkownik A nie widzi danych użytkownika B; AC3: wspólny korpus tylko do odczytu, zapis tylko administrator | testy automatyczne izolacji |
| FR-21 | COULD | Propozycje uzupełnienia dokumentacji (wyszukanie w internecie lub szkic dopisku) po odmowie odpowiedzi | AC1: nic nie trafia do korpusu bez zatwierdzenia użytkownika; AC2: zatwierdzony dopisek ma oznaczenie pochodzenia (URL lub „wygenerowane przez AI”) i jest w osobnej kolekcji; AC3: użytkownik jest informowany, że treść zapytania do wyszukiwania w internecie trafia do usług zewnętrznych | scenariusz ręczny, eval/ |
| FR-22 | SHOULD | Ostrzeżenie o treściach nietekstowych | AC1: dla PDF bez warstwy tekstowej lub z obrazami system wyświetla komunikat, że rysunki/skany nie są analizowane | test na PDF ze skanem |
| FR-23 | COULD | Analiza obrazów i rysunków (OCR lub model multimodalny) | do zdefiniowania po FR-22 | – |
| NFR-08 | MUST (jeśli FR-18) | Bezpieczeństwo aplikacji | AC1: klucze tylko w Secrets; AC2: limity typu i rozmiaru plików; AC3: treści pytań nie trafiają do logów serwera; AC4: instrukcja systemowa odporna na polecenia zawarte w dokumentach (testy prompt injection) | testy, przegląd kodu |
| NFR-09 | MUST (jeśli FR-18) | Przejrzystość przetwarzania danych | AC1: użytkownik widzi, że fragmenty są wysyłane do zewnętrznego API (Gemini); AC2: w wersji demonstracyjnej dozwolone są tylko dokumenty publiczne (darmowy poziom API może wykorzystywać treści do ulepszania produktów dostawcy – do weryfikacji aktualnych warunków); AC3: opis przechowywanych danych osobowych (e-mail, historia) i możliwość ich usunięcia – do zweryfikowania pod kątem RODO z promotorem/uczelnią | przegląd, scenariusz ręczny |
