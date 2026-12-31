"""Porównanie CONTEXT_K=3 vs 5 na realnych odpowiedziach Gemini (val_reranker_ranks.json, bez test.jsonl)."""
import argparse, json, random, re, time
from pathlib import Path
from src import config, rag
from src.ingest import load_dir

def parse_citations(text: str) -> list[int]:
    nums: set[int] = set()
    for grp in re.findall(r"\[([\d,\s–\-]+)\]", text):
        for part in grp.split(","):
            part = part.strip()
            m = re.fullmatch(r"(\d+)\s*[–\-]\s*(\d+)", part)
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                if a <= b <= a + 20:
                    nums.update(range(a, b + 1))
            elif part.isdigit():
                nums.add(int(part))
    return sorted(nums)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["ft", "rrf20"], default="ft")
    ap.add_argument("--delay", type=float, default=4.5)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    chunks = {c.id: c for c in load_dir(Path("data/docs"))}
    data = json.loads(Path("eval/results/val_reranker_ranks.json").read_text(encoding="utf-8"))
    items = data["ft_top20"]
    rk_key = "top10" if args.mode == "ft" else "rrf20_top10"

    g45, g13, gout = [], [], []
    for x in items:
        ids, g = x[rk_key], x["gold_id"]
        if g in ids[3:5]:
            g45.append((x["query"], g, ids, ids.index(g) + 1))
        elif g in ids[:3]:
            g13.append((x["query"], g, ids, ids.index(g) + 1))
        else:
            gout.append((x["query"], g, ids, (ids.index(g) + 1) if g in ids else None))

    rng = random.Random(args.seed)
    chosen = (
        [("pos_4_5", *t) for t in g45]
        + [("pos_1_3", *t) for t in rng.sample(g13, min(3, len(g13)))]
        + [("out_top5", *t) for t in rng.sample(gout, min(3, len(gout)))]
    )

    out_path = Path(f"eval/results/context_k_{args.mode}_val.json")
    prev = {}
    if args.resume and out_path.exists():
        for r in json.loads(out_path.read_text(encoding="utf-8")).get("results", []):
            prev[r["query"]] = r

    results, stopped = [], None
    for idx, (grp, q, gid, ids, grank) in enumerate(chosen, 1):
        hits = [{"id": cid, "text": chunks[cid].text, "source": chunks[cid].source, "section": getattr(chunks[cid], "section", "")} for cid in ids[:5]]
        row = prev.get(q, {"group": grp, "query": q, "gold_id": gid, "gold_rank": grank})
        for k in (3, 5):
            if f"k{k}" in row and row[f"k{k}"].get("answer"):
                c = parse_citations(row[f"k{k}"]["answer"])
                row[f"k{k}"]["cited"] = c
                row[f"k{k}"]["gold_cited"] = (grank in c if grank and grank <= k else False)
                continue
            prompt = rag.build_prompt(q, hits[:k])
            t0 = time.perf_counter()
            try:
                ans = rag.call_llm(prompt)
            except Exception as e:
                stopped = f"{type(e).__name__}: {e}"
                print(f"STOP na [{idx}/{len(chosen)}] k={k}: {stopped}")
                break
            c = parse_citations(ans)
            ref = ans.strip().startswith(config.NO_ANSWER[:25])
            row[f"k{k}"] = {"refused": ref, "cited": c, "gold_cited": (grank in c if grank and grank <= k else False), "elapsed_s": round(time.perf_counter() - t0, 2), "prompt_chars": len(prompt), "answer": ans}
            time.sleep(args.delay)
        if stopped:
            if "k3" in row or "k5" in row:
                results.append(row)
            break
        results.append(row)
        print(f"[{idx}/{len(chosen)}] {grp} rank={grank} | k3(ref={row['k3']['refused']}, cited={row['k3']['cited']}) | k5(ref={row['k5']['refused']}, cited={row['k5']['cited']})")

    out_path.write_text(json.dumps({"mode": args.mode, "model": config.GEMINI_MODEL, "stopped": stopped, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Zapisano {out_path} ({len(results)}/{len(chosen)} pytań)")

if __name__ == "__main__":
    main()