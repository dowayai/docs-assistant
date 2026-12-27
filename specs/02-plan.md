# Plan techniczny – Archiwista (wersja 0.1, powiązany ze specyfikacją v0.3)

## Architektura i moduły
| Moduł | Plik | Wymagania |
|---|---|---|
| Wczytywanie i dzielenie dokumentów | `src/ingest.py` | FR-01, FR-02 |
| Embeddingi + baza wektorowa | `src/store.py` | FR-03, FR-04, FR-05 |
| Potok RAG (prompt, odmowa, cytowania) | `src/rag.py` | FR-06, FR-07 |
| Warstwa nad modelem generującym (Gemini API) | `src/llm_providers.py` | FR-12 |
| Interfejs | `app.py` | FR-08 |
| Zbiór danych i ewaluacja | `src/dataset.py`, `scripts/` | FR-10, FR-11, NFR-05 |
| Baza odniesienia | `src/bm25.py`, `src/metrics.py` | rozdz. 6 |

## Decyzje projektowe (i powody)
- Własny potok zamiast frameworka (LangChain/LlamaIndex): pełna kontrola nad etapami i możliwość wyjaśnienia kodu na obronie.
- Chroma + `multilingual-e5-small`: działa lokalnie, wielojęzyczny (PL → EN), mały model mieści się w limitach hostingu demo.
- Generator: Gemini API za cienką warstwą abstrakcji: działa dla wszystkich użytkowników aplikacji w sieci bez instalowania czegokolwiek (decyzja autorki: bez lokalnego modelu), a zmiana modelu nie wymaga zmian w kodzie.
- Podział zbioru danych po plikach, nie po wierszach: brak wycieku między train i test (NFR-05).
- Sekrety tylko w zmiennych środowiska / Streamlit Secrets, nigdy w repozytorium.

## Etapy
1. **E1 – rdzeń RAG** (FR-01…FR-08, FR-12): zrobione.
2. **E2 – dane i punkt odniesienia**: generowanie pytań, `verify`, `split`, BM25 vs wektory, ręczny zestaw PDF. Skrypty gotowe, uruchomienie w toku.
3. **E3 – własne modele** (FR-10, FR-11): klasyfikator bramki i reranker, porównanie z progiem i z gotowymi rerankerami.
4. **E4 – porównanie wariantów generatora** (FR-12, PB3): wpływ modelu i liczby fragmentów w kontekście na jakość i czas; test ochrony kluczy NFR-04.
5. **E5 – rozszerzenia (po uzgodnieniu z promotorem):** logowanie i izolacja danych (FR-18…FR-20, NFR-08/09), tryb nauki (FR-13…FR-15), przegląd dokumentacji.
6. **E6 – tekst pracy:** rozdziały 5–7 uzupełnione wynikami, macierz śledzenia (`specs/04-traceability.md`).

## Ryzyka
| Ryzyko | Skutek | Reakcja |
|---|---|---|
| Limity darmowego Gemini | wolna generacja danych | skrypty wznawialne; można kontynuować następnego dnia |
| `torch` nie mieści się w Streamlit Cloud | demo nie startuje | lżejsze zależności lub model osadzeń przez API; własne modele tylko lokalnie |
| Szum w etykietach „bez odpowiedzi” | zawyżone/zaniżone metryki | `verify` + ręczna weryfikacja 100–150 rekordów |
| Tabele w PDF wyciągane komórka po komórce | gorsze wyszukiwanie | opisane jako ograniczenie; kandydat na FR-18 (tabele) |
| Rozszerzony zakres | brak czasu na ewaluację | rdzeń (E2–E4) przed rozszerzeniami (E5) |

## Kryteria ukończenia pracy
E2–E4 wykonane z wynikami w rozdziale 6; macierz śledzenia bez wymagań MUST bez weryfikacji.
