"""Ręczny zestaw pytań do jednego PDF-a: trafność stron (Hit@k, MRR) i zachowanie bramki progowej.

  set CHROMA_DIR=data/chroma_idanrv            (osobna baza, żeby nie mieszać z dokumentacją Chroma)
  python -m scripts.eval_manual --pdf data/docs/System_Requirements_IDANRV_Silent_Auction.pdf
  python -m scripts.eval_manual --pdf ... --answers       (dodatkowo odpowiedzi LLM do oceny ręcznej)
"""
import argparse
import json
from pathlib import Path

from src import config, rag, store
from src.ingest import load_file
from src.metrics import evaluate

QUESTIONS = Path("eval/manual_idanrv.jsonl")


def page_of(hit: dict) -> int | None:
    sec = hit["section"]
    return int(sec.split()[-1]) if sec.startswith("str.") else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--answers", action="store_true")
    a = ap.parse_args()

    chunks = load_file(Path(a.pdf))
    store.add_chunks(chunks)  # upsert po deterministycznym id – bezpieczne przy ponownym uruchomieniu
    qs = [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l]

    ranked, golds, report = [], [], []
    for q in qs:
        hits = store.search(q["question"], config.TOP_K)
        pages = [page_of(h) for h in hits]
        row = {"id": q["id"], "kind": q["kind"], "top_distance": hits[0]["distance"] if hits else None, "pages": pages}
        if q["gold_pages"]:
            # pierwsze trafienie na jakiejkolwiek właściwej stronie
            first = next((i for i, p in enumerate(pages, 1) if p in q["gold_pages"]), None)
            row["first_correct_rank"] = first
            ranked.append([f"p{p}" for p in pages])
            golds.append(f"p{q['gold_pages'][0]}" if first is None else f"p{pages[first - 1]}")
        else:
            row["gate_refuses"] = not hits or hits[0]["distance"] > config.MAX_DISTANCE
        if a.answers:
            res = rag.answer(q["question"])
            row["answer"], row["refused_by"] = res["answer"], res.get("refused_by")
        report.append(row)

    m = evaluate(ranked, golds, ks=(1, 3, config.TOP_K))
    print(f"Pytania z odpowiedzią: {m['n']}  MRR={m['MRR']:.3f}  Hit@1={m['Hit@1']:.3f}  Hit@3={m['Hit@3']:.3f}")
    print("\n| id | rodzaj | najlepsza odległość | pierwszy poprawny wynik / odmowa |\n|---|---|---|---|")
    for r in report:
        res = r.get("first_correct_rank") if "first_correct_rank" in r else ("odmowa" if r["gate_refuses"] else "NIE odrzucone")
        d = "-" if r["top_distance"] is None else f"{r['top_distance']:.3f}"
        print(f"| {r['id']} | {r['kind']} | {d} | {res} |")
    if a.answers:
        for r in report:
            print(f"\n[{r['id']}] (odmowa: {r['refused_by'] or 'nie'}) {r['answer']}")
    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path("eval/results/manual_idanrv.json").write_text(json.dumps({"summary": m, "rows": report}, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
