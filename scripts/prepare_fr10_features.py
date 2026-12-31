import json, math, re
from pathlib import Path
from src import config, store
from src.bm25 import BM25
from src.ingest import load_dir
from src.metrics import threshold_sweep

TOK = re.compile(r"\w{2,}")
IDENT = re.compile(r"`([^`]+)`|([a-z]+_[a-z0-9_]+|[a-z][a-z0-9]*[A-Z][a-zA-Z0-9]*)")
OUT, K = Path("data/finetune"), 20
tok_set = lambda s: set(TOK.findall(s.lower()))
idents = lambda q: list(dict.fromkeys((a or b).strip().lower() for a, b in IDENT.findall(q) if len((a or b).strip()) >= 2))
overlap = lambda qt, txt: len(qt & tok_set(txt)) / len(qt) if qt else 0.0
pad = lambda vals, n, fill: list(vals[:n]) + [fill] * max(0, n - len(vals))

def rrf_scores(rankings, weights, k):
    sc = {}
    for rk, w in zip(rankings, weights):
        if w <= 0:
            continue
        for pos, cid in enumerate(rk, 1):
            sc[cid] = sc.get(cid, 0.0) + w / (k + pos)
    return sc

def main():
    chunks = {c.id: c for c in load_dir(Path("data/docs"))}
    bm25 = BM25().fit([c.text for c in chunks.values()], list(chunks.keys()))
    OUT.mkdir(parents=True, exist_ok=True)
    used = {}
    for split in ("train", "val"):
        rows = [json.loads(l) for l in Path(f"data/dataset/{split}.jsonl").read_text("utf-8").splitlines() if l.strip()]
        out = []
        for i, r in enumerate(rows, 1):
            q = r["query"]
            bh, vh = bm25.search(q, K), store.search(q, K)
            bi, bs = [c for c, _ in bh], pad([s for _, s in bh], 5, 0.0)
            vi, vd = [h["id"] for h in vh], pad([h["distance"] for h in vh], 5, 1.0)
            sm = rrf_scores([bi, vi], [config.RRF_W_BM25, config.RRF_W_VECTOR], config.RRF_K)
            ri = sorted(sm, key=lambda x: (-sm[x], x))[:K]
            rs = pad([sm[c] for c in ri], 5, 0.0)
            for c in dict.fromkeys(ri + vi[:5] + bi[:5]):
                used[c] = chunks[c].text
            qt, iq = tok_set(q), idents(q)
            ov = pad([overlap(qt, chunks[c].text) for c in ri[:5]], 5, 0.0)
            m5 = sum(vd) / 5
            ih3 = max(sum(t in chunks[c].text.lower() for t in iq) / len(iq) for c in ri[:3]) if (iq and ri) else 0.0
            feats = {
                "vec_d1": round(vd[0], 6), "vec_d2": round(vd[1], 6), "vec_d3": round(vd[2], 6), "vec_d5": round(vd[4], 6),
                "vec_gap_1_2": round(vd[1]-vd[0], 6), "vec_gap_1_5": round(vd[4]-vd[0], 6),
                "vec_mean3": round(sum(vd[:3])/3, 6), "vec_mean5": round(m5, 6),
                "vec_std5": round(math.sqrt(sum((x-m5)**2 for x in vd)/5), 6),
                "bm_s1": round(bs[0], 6), "bm_s2": round(bs[1], 6), "bm_gap_1_2": round(bs[0]-bs[1], 6),
                "bm_ratio_1_2": round(bs[0]/(bs[1]+1e-6), 6), "bm_mean3": round(sum(bs[:3])/3, 6), "bm_mean5": round(sum(bs)/5, 6),
                "rrf_s1": round(rs[0], 6), "rrf_s2": round(rs[1], 6), "rrf_gap_1_2": round(rs[0]-rs[1], 6), "rrf_mean3": round(sum(rs[:3])/3, 6),
                "ov_rrf1": round(ov[0], 6), "ov_vec1": round(overlap(qt, chunks[vi[0]].text) if vi else 0.0, 6),
                "ov_max3": round(max(ov[:3]), 6), "ov_max5": round(max(ov), 6),
                "has_ident": int(bool(iq)), "ident_hit_max3": round(ih3, 6),
                "q_words": len(q.split()), "q_chars": len(q),
                "in_both_top20": len(set(bi) & set(vi)), "top1_agree": int(bool(bi and vi and bi[0]==vi[0])),
            }
            g = r.get("chunk_id")
            out.append({
                "query": q, "label": r["label"], "kind": r.get("kind"), "source": r.get("source"), "ref_chunk_id": g,
                "gold_in_top1": (r["label"]==1 and bool(ri) and ri[0]==g), "gold_in_top5": (r["label"]==1 and g in ri[:5]),
                "gold_in_top20": (r["label"]==1 and g in ri), "rrf20_ids": ri, "features": feats,
            })
            if i % 400 == 0 or i == len(rows):
                print(f"  {split}: {i}/{len(rows)}", flush=True)
        p = OUT / f"fr10_{split}.jsonl"
        p.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", "utf-8")
        print(f"Zapisano {p} ({p.stat().st_size/1e6:.2f} MB)")
        if split == "val":
            sw = threshold_sweep([x["features"]["vec_d1"] for x in out if x["label"]==1], [x["features"]["vec_d1"] for x in out if x["label"]==0], [i/100 for i in range(10, 61, 2)])
            b = max(sw, key=lambda s: s["f1"])
            print(f"MAX_DISTANCE val: best_thr={b['threshold']}, P={b['precision']:.3f}, R={b['recall']:.3f}, F1={b['f1']:.3f}")
    cp = OUT / "fr10_chunks.json"
    cp.write_text(json.dumps(used, ensure_ascii=False), "utf-8")
    print(f"Zapisano {cp} ({len(used)} chunków, {cp.stat().st_size/1e6:.2f} MB)")

if __name__ == "__main__":
    main()