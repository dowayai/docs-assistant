"""Metryki bazowe wyszukiwania (punkt odniesienia dla FR-10 i FR-11).

  python -m scripts.eval_retrieval --docs data/docs --split val

Porównuje: BM25 (własny kod), wyszukiwanie wektorowe (Chroma + e5) i fuzję RRF (eksperyment).
Dodatkowo kalibruje próg MAX_DISTANCE (bramka progowa = punkt odniesienia dla klasyfikatora FR-10).
Uwaga: fragmenty muszą być dzielone tymi samymi parametrami co przy generowaniu zbioru (id fragmentu).
"""
import argparse
import json
import time
from pathlib import Path

from src import config, store
from src.bm25 import BM25
from src.ingest import load_dir
from src.metrics import evaluate, rrf, threshold_sweep

K = 10


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", default="data/docs")
    ap.add_argument("--split", default="val", choices=["train", "val", "test"])
    ap.add_argument("--dataset", default="data/dataset")
    a = ap.parse_args()

    chunks = {c.id: c for c in load_dir(Path(a.docs))}  # unikalne po id
    rows = [json.loads(l) for l in Path(a.dataset, f"{a.split}.jsonl").read_text(encoding="utf-8").splitlines() if l]
    known = [r for r in rows if r["label"] == 0 or r["chunk_id"] in chunks]
    if len(known) < len(rows):
        print(f"UWAGA: {len(rows) - len(known)} wierszy wskazuje fragmenty spoza korpusu (zmienione parametry chunkingu?)")
    pos = [r for r in rows if r["label"] == 1 and r["chunk_id"] in chunks]

    print(f"Korpus: {len(chunks)} fragmentów; pytań z odpowiedzią ({a.split}): {len(pos)}")
    if store.collection().count() < len(chunks):
        print("Indeksuję fragmenty w Chroma (jednorazowo)...")
        store.add_chunks(list(chunks.values()))
    bm25 = BM25().fit([c.text for c in chunks.values()], list(chunks.keys()))

    def run(queries):
        out = {"bm25": [], "vector": [], "rrf": []}
        t = {"bm25": 0.0, "vector": 0.0}
        for q in queries:
            t0 = time.time(); b = [i for i, _ in bm25.search(q, K)]; t["bm25"] += time.time() - t0
            t0 = time.time(); v = [h["id"] for h in store.search(q, K)]; t["vector"] += time.time() - t0
            out["bm25"].append(b); out["vector"].append(v); out["rrf"].append(rrf([b, v])[:K])
        return out, t

    rankings, times = run([r["query"] for r in pos])
    golds = [r["chunk_id"] for r in pos]
    results = {name: evaluate(rk, golds) for name, rk in rankings.items()}
    for name in ("bm25", "vector"):
        results[name]["ms_per_query"] = 1000 * times[name] / max(len(pos), 1)

    print("\n| metoda | n | MRR | Hit@1 | Hit@3 | Hit@5 | Hit@10 |\n|---|---|---|---|---|---|---|")
    for name, m in results.items():
        print(f"| {name} | {m['n']} | {m['MRR']:.3f} | {m['Hit@1']:.3f} | {m['Hit@3']:.3f} | {m['Hit@5']:.3f} | {m['Hit@10']:.3f} |")

    # kalibracja progu odległości: najlepszy fragment dla pytań z i bez odpowiedzi
    d_pos = [store.search(r["query"], 1)[0]["distance"] for r in pos]
    neg_rows = [r for r in rows if r["label"] == 0]
    d_neg = [h[0]["distance"] for r in neg_rows if (h := store.search(r["query"], 1))]
    sweep = threshold_sweep(d_pos, d_neg, [x / 100 for x in range(10, 61, 2)])
    best = max(sweep, key=lambda s: s["f1"]) if sweep else None
    if best:
        print(f"\nNajlepszy próg odległości (F1): {best['threshold']}  "
              f"precision={best['precision']:.3f} recall={best['recall']:.3f} f1={best['f1']:.3f}  (obecnie MAX_DISTANCE={config.MAX_DISTANCE})")

    out = {"split": a.split, "embedding_model": config.EMBEDDING_MODEL, "chunk_max_chars": config.CHUNK_MAX_CHARS,
           "chunk_overlap": config.CHUNK_OVERLAP, "n_corpus_chunks": len(chunks), "retrieval": results,
           "threshold_best": best, "threshold_sweep": sweep, "date": time.strftime("%Y-%m-%d %H:%M")}
    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path(f"eval/results/baseline_{a.split}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nZapisano eval/results/baseline_{a.split}.json")


if __name__ == "__main__":
    main()
