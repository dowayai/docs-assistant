# Zasady projektu (constitution) – Archiwista

1. Specyfikacja jest źródłem prawdy. Kod i testy wynikają z `specs/01-spec.md`; zmiana zachowania = najpierw zmiana specyfikacji.
2. Każde wymaganie ma identyfikator (FR-xx / NFR-xx), kryteria akceptacji (AC) i co najmniej jeden test lub pytanie w `eval/`.
3. Odpowiedzi opierają się wyłącznie na znalezionych fragmentach dokumentacji; przy braku podstaw system odmawia.
4. Każda odpowiedź zawiera cytowanie źródeł (plik + sekcja). Nie twierdzimy, że system „nie halucynuje" – mierzymy to (faithfulness).
5. Generator tekstu jest wymiennym modułem (FR-12). Wartość projektu leży w przetwarzaniu dokumentów, własnych modelach (klasyfikator, reranker), trybie nauki i ewaluacji.
6. Tryb on-premise nie wysyła danych poza komputer użytkownika (NFR-04) – i jest to testowane.
7. Konfiguracja w `src/config.py` / zmiennych środowiska, nie w logice.
8. Zmiany specyfikacji zapisujemy w `specs/CHANGELOG.md` z uzasadnieniem (materiał do rozdz. 5.5 pracy).
