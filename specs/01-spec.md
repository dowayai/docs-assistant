# Specyfikacja v0.2 – Archiwista (asystent dokumentacji technicznej)

Priorytety: MUST – rdzeń pracy, SHOULD – planowane, COULD – jeśli starczy czasu.

## Użytkownicy i scenariusze
- U1: inżynier szuka odpowiedzi w obszernej dokumentacji technicznej (tryb „Technical").
- U2: nowa osoba w zespole uczy się materiału (tryb „Learning").
- U3: firma, która nie może wysyłać dokumentów do chmury, uruchamia system lokalnie (on-premise).

## Korpus referencyjny
Dokumentacja Chroma (angielska, Markdown/MDX, licencja Apache-2.0), pobierana `scripts/fetch_corpus.py` z zapisem wersji (commit). Pytania użytkownika: po polsku (scenariusz PL → EN), dopuszczalnie po angielsku.

## Wymagania funkcjonalne
| ID | Pri. | Wymaganie | Kryteria akceptacji (AC) | Weryfikacja |
|---|---|---|---|---|
| FR-01 | MUST | Indeksacja dokumentów MD, MDX, TXT, PDF | AC1: obsługiwany plik trafia do indeksu (MDX bez znaczników JSX i front matter); AC2: nieobsługiwany format → czytelny błąd | tests/test_ingest.py |
| FR-02 | MUST | Podział na fragmenty z zachowaniem struktury | AC1: fragment ≤ `CHUNK_MAX_CHARS`; AC2: metadane `source`, `section`; AC3: `#` w bloku kodu nie jest nagłówkiem | tests/test_ingest.py |
| FR-03 | MUST | Embeddingi wielojęzyczne | AC1: ten sam model dla dokumentów i pytań; AC2: pytanie PL znajduje fragment EN | eval/ (Recall@k PL→EN) |
| FR-04 | MUST | Baza wektorowa z metadanymi | AC1: indeks dostępny po restarcie; AC2: ponowna indeksacja nie duplikuje (NFR-02) | ręczny scenariusz, smoke test |
| FR-05 | MUST | Wyszukiwanie top-k | AC1: ≤ k fragmentów z odległością i metadanymi | eval/ (Recall@k, MRR) |
| FR-06 | MUST | Odpowiedź LLM z cytowaniem | AC1: odpowiedź zawiera odwołania [n] do podanych fragmentów | eval/ (poprawność cytowań) |
| FR-07 | MUST | Odmowa przy braku podstaw | AC1: brak fragmentów lub odrzucenie przez bramkę → stała odpowiedź, LLM nie jest wywoływany | tests/test_rag.py, eval/ |
| FR-08 | MUST | Interfejs Streamlit | AC1: źródła widoczne z odpowiedzią; AC2: widoczny tryb pracy (lokalny / demo) | scenariusz ręczny |
| FR-09 | SHOULD | Ocena odpowiedzi przez użytkownika | AC1: ocena zapisywana w `data/feedback.jsonl` | scenariusz ręczny |
| FR-10 | MUST | **Własny klasyfikator „czy fragment odpowiada na pytanie"** (bramka) – model wytrenowany w projekcie, wejście: (pytanie, najlepszy fragment) | AC1: raport Accuracy/Precision/Recall/F1 na zbiorze testowym; AC2: porównanie z samym progiem odległości (`MAX_DISTANCE`) | eval/ |
| FR-11 | MUST | **Własny reranker** – douczony cross-encoder przestawiający kandydatów z wyszukiwania | AC1: MRR i Hit@1/@3 dla: bez rerankera, gotowy reranker, douczony | eval/ |
| FR-12 | MUST | Wymienny dostawca LLM (Strategy) | AC1: `LLM_PROVIDER` = `ollama` (lokalnie) lub `gemini` (API) bez zmian w kodzie logiki; AC2: porównanie jakości i czasu obu | tests, eval/ |
| FR-13 | SHOULD | Przełącznik trybów Technical / Learning w UI | AC1: oba tryby dostępne z paska bocznego | scenariusz ręczny |
| FR-14 | SHOULD | Tryb Learning: konspekt sekcji (TextRank) | AC1: 3–5 zdań z sekcji wybranych algorytmem ekstrakcyjnym | tests, ocena ręczna |
| FR-15 | SHOULD | Tryb Learning: zadania do samosprawdzenia (cloze, pytania) | AC1: zadanie ma poprawną odpowiedź wynikającą z tekstu i natychmiastowe sprawdzenie | tests, ocena ręczna |
| FR-16 | COULD | Automatyczna kategoryzacja fragmentów i filtr w UI | AC1: fragment ma kategorię; filtr zawęża wyszukiwanie | ręczny scenariusz |
| FR-17 | COULD | Ekstrakcyjne QA (wskazanie fragmentu odpowiedzi) | AC1: raport EM i token-F1 | eval/ |

## Wymagania niefunkcjonalne
- NFR-01: parametry (modele, k, progi, dostawca LLM) konfigurowalne bez zmiany kodu.
- NFR-02: ponowna indeksacja tych samych plików nie duplikuje fragmentów.
- NFR-03: odpowiedź na pytanie w trybie lokalnym w rozsądnym czasie; czas jest mierzony (NFR-07).
- **NFR-04 (prywatność on-premise):** przy `LLM_PROVIDER=ollama`, z wstępnie pobranymi modelami (`HF_HUB_OFFLINE=1`), cały potok (indeksacja → odpowiedź) nie wykonuje połączeń sieciowych poza pętlą zwrotną. AC: test z zablokowanymi gniazdami do adresów innych niż loopback.
- NFR-05: powtarzalność eksperymentów – stałe ziarno, podział zbioru danych **po dokumentach** (bez przecieku train/test), zapisana wersja korpusu i bibliotek.
- NFR-06: scenariusz PL → EN działa i jest mierzony osobno.
- NFR-07: czas odpowiedzi i liczba źródeł logowane do analizy (rozdz. 6).

## Zbiór danych (rozdz. 6)
Pytania PL generowane półautomatycznie (LLM) z fragmentów EN: 3 odpowiadalne + 1 „z tej dziedziny, bez odpowiedzi" na fragment, plus pytania spoza dziedziny. Podział train/val/test po plikach (70/15/15). Ręczna weryfikacja 100–150 rekordów (w tym pytań „bez odpowiedzi", które mogą jednak mieć odpowiedź w innym fragmencie korpusu). Formaty: `data/dataset/{train,val,test}.jsonl`, `stats.json`.

## Poza zakresem v0.2
HTML, wyszukiwanie hybrydowe (BM25 + wektory), OCR skanów PDF, trenowanie własnego generatywnego LLM.
