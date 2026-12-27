# Zasady projektu (constitution) – Archiwista

1. Specyfikacja jest źródłem prawdy. Kod i testy wynikają z `specs/01-spec.md`; zmiana zachowania = najpierw zmiana specyfikacji.
2. Każde wymaganie ma identyfikator (FR-xx / NFR-xx), kryteria akceptacji (AC) i co najmniej jeden test lub pytanie w `eval/`.
3. Odpowiedzi opierają się wyłącznie na znalezionych fragmentach dokumentacji; przy braku podstaw system odmawia.
4. Każda odpowiedź zawiera cytowanie źródeł (plik + sekcja). Nie twierdzimy, że system „nie halucynuje" – mierzymy to (faithfulness).
5. Generator tekstu (Gemini API) jest odseparowany od reszty systemu cienką warstwą (FR-12). Wartość projektu leży w przetwarzaniu dokumentów, własnych modelach (klasyfikator, reranker), trybie nauki i ewaluacji.
6. Klucze API i dane użytkowników są chronione: sekrety poza repozytorium (NFR-04, testowane), izolacja danych użytkowników, a użytkownik jest informowany, że fragmenty trafiają do zewnętrznego API.
7. Konfiguracja w `src/config.py` / zmiennych środowiska, nie w logice.
8. Zmiany specyfikacji zapisujemy w `specs/CHANGELOG.md` z uzasadnieniem (materiał do rozdz. 5.5 pracy).
