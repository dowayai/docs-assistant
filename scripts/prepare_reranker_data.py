"""Przygotowuje pary treningowe i pulę kandydatów val do douczenia rerankera (FR-11, T14) w Colab GPU.

Nie dotyka data/dataset/test.jsonl. Wyklucza z negatywów zarówno gold chunk_id,
jak i wszelkie kopie identycznego tekstu pod innym id.
"""
import json
import random
from pathlib import Path

from src import config, store
from src.bm25 import BM25
from src.ingest import load_dir
from src.metrics import rrf

SEED = 42
TOP_K = 20
N_HARD = 3
N_MID = 1
OUT_DIR = Path("data/finetune")


def load_positives(path: Path, chunks: dict) -> list[dict]:
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r for r in rows if r["label"] == 1 and r["chunk_id"] in chunks]


def search_pair(query: str, bm25: BM25, k: int) -> tuple[list[str], list[str]]:
    bm = [cid for cid, _ in bm25.search(query, k)]
    vec = [h["id"] for h in store.search(query, k)]
    return bm, vec


def main() -> None:
    rng = random.Random(SEED)
    chunks = {c.id: c for c in load_dir(Path("data/docs"))}
    bm25 = BM25().fit([c.text for c in chunks.values()], list(chunks.keys()))
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Train: 1 pozytyw + do N_HARD trudnych + N_MID średnich negatywów z RRF top-20
    tr_pos = load_positives(Path("data/dataset/train.jsonl"), chunks)
    pairs = []
    skipped_exact_dups = 0
    gold_in_top20 = 0
    for idx, r in enumerate(tr_pos, 1):
        gid = r["chunk_id"]
        gtext = chunks[gid].text
        gtext_norm = gtext.strip()
        bm, vec = search_pair(r["query"], bm25, TOP_K)
        cands20 = rrf([bm, vec], k=config.RRF_K, weights=[config.RRF_W_BM25, config.RRF_W_VECTOR])[:TOP_K]
        if gid in cands20:
            gold_in_top20 += 1

        neg_pool = []
        for cid in cands20:
            if cid == gid:
                continue
            if chunks[cid].text.strip() == gtext_norm:
                skipped_exact_dups += 1
                continue
            neg_pool.append(cid)

        hard = neg_pool[:N_HARD]
        rest = neg_pool[N_HARD:]
        mid = rng.sample(rest, min(N_MID, len(rest))) if rest else []
        chosen_neg = hard + mid

        pairs.append({"query": r["query"], "text": gtext, "label": 1, "chunk_id": gid, "neg_type": None})
        for nid in chosen_neg:
            ntype = "hard" if nid in hard else "mid"
            pairs.append({"query": r["query"], "text": chunks[nid].text, "label": 0, "chunk_id": nid, "neg_type": ntype})

        if idx % 200 == 0 or idx == len(tr_pos):
            print(f"  train: {idx}/{len(tr_pos)}", flush=True)

    tr_out = OUT_DIR / "train_pairs.jsonl"
    tr_out.write_text("\n".join(json.dumps(p, ensure_ascii=False) for p in pairs) + "\n", encoding="utf-8")

    # 2. Val: exact candidate pools top-10 i top-20 z jednego wyszukiwania k=20 (bez E5/Chroma w Colab)
    va_pos = load_positives(Path("data/dataset/val.jsonl"), chunks)
    val_records = []
    for idx, r in enumerate(va_pos, 1):
        bm, vec = search_pair(r["query"], bm25, TOP_K)
        cands10 = rrf([bm[:10], vec[:10]], k=config.RRF_K, weights=[config.RRF_W_BM25, config.RRF_W_VECTOR])[:10]
        cands20 = rrf([bm, vec], k=config.RRF_K, weights=[config.RRF_W_BM25, config.RRF_W_VECTOR])[:TOP_K]
        union = list(dict.fromkeys(cands10 + cands20))
        val_records.append({
            "query": r["query"],
            "gold_id": r["chunk_id"],
            "rrf10_ids": cands10,
            "rrf20_ids": cands20,
            "candidates": [{"id": cid, "text": chunks[cid].text} for cid in union],
        })
        if idx % 50 == 0 or idx == len(va_pos):
            print(f"  val: {idx}/{len(va_pos)}", flush=True)

    va_out = OUT_DIR / "val_candidates.jsonl"
    va_out.write_text("\n".join(json.dumps(v, ensure_ascii=False) for v in val_records) + "\n", encoding="utf-8")

    n_pos_p = sum(1 for p in pairs if p["label"] == 1)
    n_neg_p = sum(1 for p in pairs if p["label"] == 0)
    print(f"\nGOTOWE (seed={SEED}, RRF={config.RRF_W_BM25}:{config.RRF_W_VECTOR}, TOP_K={TOP_K}):")
    print(f"  train_pairs.jsonl: {len(pairs)} par (pos={n_pos_p}, neg={n_neg_p}, {tr_out.stat().st_size / 1e6:.1f} MB)")
    print(f"  gold w train top-20: {gold_in_top20}/{len(tr_pos)} | wykluczono kopii tekstu gold z negatywów: {skipped_exact_dups}")
    print(f"  val_candidates.jsonl: {len(val_records)} zapytań ({va_out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()