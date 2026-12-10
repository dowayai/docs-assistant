"""Użycie:
  python -m scripts.build_dataset generate --docs data/docs --limit 20      # próba na 20 fragmentach
  python -m scripts.build_dataset generate --docs data/docs --sleep 4       # pełna generacja (limity darmowego API)
  python -m scripts.build_dataset verify                                    # usuwa pytania "bez odpowiedzi", które mają odpowiedź w innym fragmencie
  python -m scripts.build_dataset split                                     # train/val/test po plikach
"""
import argparse
import json
from pathlib import Path

from src import dataset, llm_providers
from src.ingest import load_dir

RAW = Path("data/dataset/raw.jsonl")
VERIFIED = Path("data/dataset/verified.jsonl")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--docs", default="data/docs")
    g.add_argument("--per-chunk", type=int, default=3)
    g.add_argument("--limit", type=int)
    g.add_argument("--sleep", type=float, default=0.0)
    v = sub.add_parser("verify")
    v.add_argument("--docs", default="data/docs")
    v.add_argument("--top-k", type=int, default=5)
    v.add_argument("--sleep", type=float, default=0.0)
    s = sub.add_parser("split")
    s.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    if a.cmd == "generate":
        chunks = load_dir(Path(a.docs))
        print(f"Fragmentów: {len(chunks)}, użytecznych: {sum(dataset.usable_chunk(c) for c in chunks)}")
        llm = lambda prompt: llm_providers.generate(prompt, system=dataset.SYSTEM, temperature=0.4, max_tokens=500)
        n = dataset.generate_raw(chunks, llm, RAW, a.per_chunk, a.sleep, a.limit)
        print(f"Zapisano rekordów: {n} -> {RAW}")
    elif a.cmd == "verify":
        import time
        from src import store
        chunks = {c.id: c for c in load_dir(Path(a.docs))}
        if store.collection().count() < len(chunks):
            print("Indeksuję fragmenty w Chroma (jednorazowo)...")
            store.add_chunks(list(chunks.values()))
        llm = lambda prompt: llm_providers.generate(prompt, system=dataset.SYSTEM, temperature=0.0, max_tokens=50)
        done = set()
        if VERIFIED.exists():
            done = {json.loads(l)["chunk_id"] for l in VERIFIED.read_text(encoding="utf-8").splitlines() if l}
        todo = [r for r in (json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l)
                if r["chunk_id"] not in done]
        dropped = 0
        with open(VERIFIED, "a", encoding="utf-8") as fh:
            for i, rec in enumerate(todo, 1):
                try:
                    out = dataset.verify_record(rec, store.search, llm, a.top_k)
                except Exception as e:
                    print(f"[{i}/{len(todo)}] błąd LLM: {e}")
                    continue
                dropped += len(out["unanswerable_dropped"])
                fh.write(json.dumps(out, ensure_ascii=False) + "\n")
                fh.flush()
                time.sleep(a.sleep)
        print(f"Zweryfikowano: {len(todo)} rekordów, odrzucono pytań 'bez odpowiedzi': {dropped} -> {VERIFIED}")
    else:
        src = VERIFIED if VERIFIED.exists() else RAW
        print(f"Źródło: {src}")
        recs = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l]
        print(json.dumps(dataset.write_splits(recs, RAW.parent, a.seed), indent=2))


if __name__ == "__main__":
    main()
