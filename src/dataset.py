"""Budowa zbioru danych (FR-10, FR-11, rozdział 6): pytania PL do fragmentów dokumentacji EN.

Podział train/val/test jest robiony PO DOKUMENTACH (nie po wierszach), żeby pytania
wygenerowane z tego samego pliku nie trafiły jednocześnie do treningu i testu (NFR-05).
"""
import json
import random
import re
import time
from pathlib import Path

from src.ingest import Chunk
from src.llm_providers import DailyQuotaExceeded

SYSTEM = "Jesteś ekspertem tworzącym zbiór testowy dla systemu pytań i odpowiedzi do dokumentacji technicznej."

PROMPT = """Poniżej fragment dokumentacji technicznej (po angielsku).
Plik: <<SOURCE>>, sekcja: <<SECTION>>

<<<
<<TEXT>>
>>>

Napisz po polsku pytania, jakie zadałby pracownik, który NIE widział tego fragmentu:
- "answerable": <<N>> różne pytania, na które odpowiedź znajduje się w tym fragmencie,
- "unanswerable": 1 pytanie z tej samej dziedziny, na które ten fragment NIE odpowiada.
Zasady:
- pytania mają być zrozumiałe bez fragmentu (nie pisz "w tekście", "we fragmencie"), naturalne, 10-200 znaków;
- każde pytanie dotyczy innego faktu; nie pytaj, gdzie znaleźć link, notebook lub stronę;
- zachowaj angielskie terminy techniczne tak, jak w dokumentacji (np. collection, embedding, fork, query), nie tłumacz ich na siłę;
- w pytaniach o kod lub konfigurację wskaż konkretną technologię, SDK lub narzędzie z fragmentu; nie pytaj, gdzie kliknąć, aby skopiować klucz API, ani o wartości przykładowych identyfikatorów;
- pytanie "unanswerable" ma dotyczyć konkretnego szczegółu (liczba, limit, cena, wersja, ograniczenie), którego ten fragment na pewno nie podaje.
Odpowiedz WYŁĄCZNIE obiektem JSON:
{"answerable": ["...", "..."], "unanswerable": ["..."]}"""

OFF_TOPIC = [
    "Jaka jest dziś pogoda w Warszawie?", "Jak ugotować dobry rosół?", "Kto wygrał ostatnie mistrzostwa świata w piłce nożnej?",
    "Ile kosztuje bilet kolejowy z Krakowa do Gdańska?", "Jak nauczyć psa komendy siad?", "Podaj przepis na szarlotkę.",
    "Jaka jest stolica Australii?", "Jak założyć działalność gospodarczą w Polsce?", "Polecisz dobry film na wieczór?",
    "Jak zmienić oponę w samochodzie?", "Kiedy wypada Wielkanoc w przyszłym roku?", "Jak schudnąć 5 kilogramów?",
    "Kto napisał Pana Tadeusza?", "Jak działa silnik spalinowy?", "Ile godzin trwa lot do Nowego Jorku?",
    "Jak zrobić pranie w pralce automatycznej?", "Jakie są objawy przeziębienia?", "Gdzie kupić tanie bilety lotnicze?",
    "Jak nauczyć się grać na gitarze?", "Jaki jest najwyższy szczyt w Polsce?", "Jak obliczyć pole koła?",
    "Opowiedz dowcip o programistach.", "Jak zaparzyć idealną kawę?", "Co zobaczyć w Rzymie w trzy dni?",
    "Jak napisać CV bez doświadczenia?", "Jaki jest kurs euro do złotego?", "Jak posadzić pomidory na balkonie?",
    "Kto był pierwszym królem Polski?", "Jak naprawić kapiący kran?", "Jak złożyć PIT online?",
    "Jakie są zasady gry w szachy?", "Ile kalorii ma banan?", "Jak przygotować się do egzaminu prawa jazdy?",
    "Kiedy jest następne zaćmienie Słońca?", "Jak wyczyścić zapchany zlew?", "Podaj tekst hymnu Polski.",
    "Jak działa kredyt hipoteczny?", "Jaka jest najlepsza pora na sadzenie róż?", "Jak zaplanować wesele?",
    "Który smartfon ma najlepszy aparat?",
]


def usable_chunk(c: Chunk, min_chars: int = 300, max_chars: int = 1500) -> bool:
    """Odrzuca fragmenty zbyt krótkie, prawie samo kodowe lub nawigacyjne."""
    t = c.text
    if not (min_chars <= len(t) <= max_chars):
        return False
    letters = sum(ch.isalpha() for ch in t)
    return letters / len(t) > 0.55 and len(t.split()) >= 40


def parse_llm_json(text: str) -> dict | None:
    text = re.sub(r"```(?:json)?", "", text)
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        obj = json.loads(text[a:b + 1])
    except json.JSONDecodeError:
        return None

    def clean(v):
        return [q.strip() for q in v if isinstance(q, str) and 10 <= len(q.strip()) <= 200 and q.strip().endswith("?")] \
            if isinstance(v, list) else []

    ans, unans = clean(obj.get("answerable")), clean(obj.get("unanswerable"))
    return {"answerable": ans, "unanswerable": unans} if ans else None


def build_prompt(c: Chunk, per_chunk: int) -> str:
    return (PROMPT.replace("<<SOURCE>>", c.source).replace("<<SECTION>>", c.section)
            .replace("<<TEXT>>", c.text).replace("<<N>>", str(per_chunk)))


def generate_raw(chunks: list[Chunk], llm, out_path: Path, per_chunk: int = 3,
                 sleep: float = 0.0, limit: int | None = None, log=print, error_sleep: float = 30.0) -> int:
    """Generuje pytania dla fragmentów; wznawialne (pomija już zapisane chunk_id).
    Przy błędzie API (np. limit 429) robi dłuższą pauzę, zamiast przelatywać przez kolejne fragmenty."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out_path.exists():
        done = {json.loads(l)["chunk_id"] for l in out_path.read_text(encoding="utf-8").splitlines() if l}
    stale = done - {c.id for c in chunks}
    if stale:
        raise ValueError(f"{out_path} zawiera {len(stale)} rekordów ze starego podziału na fragmenty "
                         f"(inne identyfikatory). Usuń plik albo uruchom z --fresh, żeby nie mieszać dwóch wersji.")
    todo = [c for c in chunks if usable_chunk(c) and c.id not in done]
    if limit:
        todo = todo[:limit]
    written = 0
    with open(out_path, "a", encoding="utf-8") as fh:
        for i, c in enumerate(todo, 1):
            try:
                parsed = parse_llm_json(llm(build_prompt(c, per_chunk)))
            except DailyQuotaExceeded as e:
                log(f"[{i}/{len(todo)}] {e} Postęp zapisany – uruchom ponownie (bez --fresh), żeby kontynuować.")
                break
            except Exception as e:
                log(f"[{i}/{len(todo)}] błąd LLM: {e} – pauza {error_sleep:.0f} s")
                time.sleep(error_sleep)
                continue
            if parsed is None:
                log(f"[{i}/{len(todo)}] niepoprawna odpowiedź – pomijam")
                time.sleep(sleep)
                continue
            fh.write(json.dumps({"chunk_id": c.id, "source": c.source, "section": c.section,
                                 "text": c.text, **parsed}, ensure_ascii=False) + "\n")
            fh.flush()
            written += 1
            if i % 20 == 0:
                log(f"[{i}/{len(todo)}] zapisano {written}")
            time.sleep(sleep)
    return written


def _tokens(q: str) -> frozenset:
    return frozenset(w for w in re.findall(r"\w+", q.lower()) if len(w) > 2)


def dedupe_records(records: list[dict], threshold: float = 0.8) -> tuple[list[dict], int]:
    """Usuwa prawie identyczne pytania (podobieństwo Jaccarda słów >= threshold), osobno dla pytań z odpowiedzią i bez.
    Zostaje pierwsze wystąpienie. Zapobiega np. dziesiątkom powtórzeń tego samego pytania o limity z podobnych fragmentów."""
    dropped = 0
    out = [dict(r) for r in records]
    for key in ("answerable", "unanswerable"):
        seen: list[frozenset] = []
        for r in out:
            kept = []
            for q in r[key]:
                t = _tokens(q)
                if t and any(len(t & u) / len(t | u) >= threshold for u in seen):
                    dropped += 1
                    continue
                seen.append(t)
                kept.append(q)
            r[key] = kept
    return out, dropped


VERIFY_PROMPT = """Pytanie użytkownika: <<Q>>

Fragmenty dokumentacji:
<<CTX>>

Czy KTÓRYKOLWIEK z fragmentów zawiera odpowiedź na to pytanie (choćby częściową, konkretną)?
Odpowiedz WYŁĄCZNIE obiektem JSON: {"answered": true} albo {"answered": false}"""


def verify_record(rec: dict, search, llm, top_k: int = 5) -> dict:
    """Usuwa z 'unanswerable' pytania, na które odpowiada jakikolwiek fragment korpusu.
    search(query, k) -> lista słowników z kluczem 'text'. Przy niejasnej odpowiedzi pytanie jest odrzucane."""
    kept, dropped = [], []
    for q in rec["unanswerable"]:
        ctx = "\n\n".join(f"[{i}] {h['text']}" for i, h in enumerate(search(q, top_k), 1))
        raw = llm(VERIFY_PROMPT.replace("<<Q>>", q).replace("<<CTX>>", ctx))
        a, b = raw.find("{"), raw.rfind("}")
        try:
            answered = json.loads(raw[a:b + 1]).get("answered") if a >= 0 and b > a else True
        except json.JSONDecodeError:
            answered = True
        (dropped if answered is not False else kept).append(q)
    return {**rec, "unanswerable": kept, "unanswerable_dropped": dropped}


def split_sources(sources: list[str], seed: int = 42, ratios=(0.7, 0.15, 0.15)) -> dict[str, str]:
    srcs = sorted(set(sources))
    random.Random(seed).shuffle(srcs)
    n = len(srcs)
    n_train = max(1, round(n * ratios[0]))
    n_val = max(1, round(n * ratios[1])) if n >= 3 else 0
    split = {}
    for i, s in enumerate(srcs):
        split[s] = "train" if i < n_train else ("val" if i < n_train + n_val else "test")
    return split


def make_rows(records: list[dict], seed: int = 42) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    split_of = split_sources([r["source"] for r in records], seed)
    rows: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
    by_split_chunks: dict[str, list[str]] = {"train": [], "val": [], "test": []}
    for r in records:
        sp = split_of[r["source"]]
        by_split_chunks[sp].append(r["chunk_id"])
        for q in r["answerable"]:
            rows[sp].append({"query": q, "chunk_id": r["chunk_id"], "source": r["source"], "label": 1, "kind": "answerable"})
        for q in r["unanswerable"]:
            rows[sp].append({"query": q, "chunk_id": r["chunk_id"], "source": r["source"], "label": 0, "kind": "same_topic_unanswerable"})
    # pytania spoza dziedziny – też dzielone między podzbiory, żeby test ich nie widział
    off = OFF_TOPIC[:]
    rng.shuffle(off)
    cuts = {"train": off[:28], "val": off[28:34], "test": off[34:]}
    for sp, qs in cuts.items():
        pool = by_split_chunks[sp]
        if not pool:
            continue
        for q in qs:
            for _ in range(3):  # kilka losowych par na pytanie
                rows[sp].append({"query": q, "chunk_id": rng.choice(pool), "source": None, "label": 0, "kind": "off_topic"})
    for sp in rows:
        rng.shuffle(rows[sp])
    return rows


def write_splits(records: list[dict], out_dir: Path, seed: int = 42) -> dict:
    rows = make_rows(records, seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    stats = {}
    for sp, rs in rows.items():
        (out_dir / f"{sp}.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rs) + "\n", encoding="utf-8")
        stats[sp] = {"rows": len(rs), "positive": sum(r["label"] for r in rs),
                     "kinds": {k: sum(r["kind"] == k for r in rs) for k in ("answerable", "same_topic_unanswerable", "off_topic")}}
    (out_dir / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats
