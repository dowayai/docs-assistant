"""Użycie:
  python -m scripts.build_dataset generate --docs data/docs --limit 20      # próba na 20 fragmentach
  python -m scripts.build_dataset generate --docs data/docs --sleep 4       # pełna generacja (limity darmowego API)
  python -m scripts.build_dataset split                                     # train/val/test po plikach
"""
import argparse
import json
from pathlib import Path

from src import dataset, llm_providers
from src.ingest import SUPPORTED, load_file

RAW = Path("data/dataset/raw.jsonl")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--docs", default="data/docs")
    g.add_argument("--per-chunk", type=int, default=3)
    g.add_argument("--limit", type=int)
    g.add_argument("--sleep", type=float, default=0.0)
    s = sub.add_parser("split")
    s.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    if a.cmd == "generate":
        root = Path(a.docs)
        chunks = []
        for p in sorted(root.rglob("*")):
            if p.suffix.lower() in SUPPORTED and p.is_file():
                chunks += load_file(p, source=p.relative_to(root).as_posix())
        print(f"Fragmentów: {len(chunks)}, użytecznych: {sum(dataset.usable_chunk(c) for c in chunks)}")
        llm = lambda prompt: llm_providers.generate(prompt, system=dataset.SYSTEM, temperature=0.4, max_tokens=500)
        n = dataset.generate_raw(chunks, llm, RAW, a.per_chunk, a.sleep, a.limit)
        print(f"Zapisano rekordów: {n} -> {RAW}")
    else:
        recs = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l]
        print(json.dumps(dataset.write_splits(recs, RAW.parent, a.seed), indent=2))


if __name__ == "__main__":
    main()
