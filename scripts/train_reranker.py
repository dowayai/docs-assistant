"""Дообучение cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 на train_pairs.jsonl (FR-11, T14).

Подбор epoch и lr выполняется строго по val_candidates.jsonl; test.jsonl не используется.
"""
import argparse
import gc
import json
import math
import random
import time
from pathlib import Path

import torch
from torch.optim import AdamW
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


class PairDataset(Dataset):
    def __init__(self, rows: list[dict]):
        self.rows = rows

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> dict:
        return self.rows[idx]


def evaluate_rankings(ranked_lists: list[list[str]], golds: list[str], ks=(1, 3, 5, 10)) -> dict:
    n = len(golds)
    mrr = 0.0
    hits = {k: 0 for k in ks}
    for rk, g in zip(ranked_lists, golds):
        if g in rk:
            pos = rk.index(g) + 1
            mrr += 1.0 / pos
            for k in ks:
                if pos <= k:
                    hits[k] += 1
    out = {"MRR": mrr / n}
    for k in ks:
        out[f"Hit@{k}"] = hits[k] / n
    return out


def rerank_ids(cands: list[str], score_map: dict[str, float]) -> list[str]:
    return sorted(cands, key=lambda cid: (-score_map[cid], cid))


def binom_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))


@torch.no_grad()
def score_val(model, tokenizer, val_rows: list[dict], device, max_length: int, batch_size: int = 64):
    model.eval()
    flat_pairs = []
    spans = []
    for rec in val_rows:
        start = len(flat_pairs)
        q = rec["query"]
        for cand in rec["candidates"]:
            flat_pairs.append((q, cand["text"]))
        spans.append((start, len(flat_pairs)))

    all_scores: list[float] = []
    use_fp16 = device.type == "cuda"
    for i in range(0, len(flat_pairs), batch_size):
        chunk = flat_pairs[i:i + batch_size]
        enc = tokenizer(
            [p[0] for p in chunk],
            [p[1] for p in chunk],
            padding=True,
            truncation="only_second",
            max_length=max_length,
            return_tensors="pt",
        )
        enc = {k: v.to(device, non_blocking=True) for k, v in enc.items()}
        with torch.amp.autocast("cuda", dtype=torch.float16, enabled=use_fp16):
            logits = model(**enc).logits.squeeze(-1)
        all_scores.extend(logits.float().cpu().tolist())

    golds = [r["gold_id"] for r in val_rows]
    rk10, rk20 = [], []
    for rec, (st, en) in zip(val_rows, spans):
        smap = {cand["id"]: sc for cand, sc in zip(rec["candidates"], all_scores[st:en])}
        rk10.append(rerank_ids(rec["rrf10_ids"], smap))
        rk20.append(rerank_ids(rec["rrf20_ids"], smap))
    return (
        evaluate_rankings(rk10, golds),
        evaluate_rankings(rk20, golds),
        rk10,
        rk20,
    )


def compare_rankings(base_rk, new_rk, golds) -> dict:
    out = {}
    for k in (1, 3, 5):
        gain = sum(1 for b, r, g in zip(base_rk, new_rk, golds) if (g not in b[:k]) and (g in r[:k]))
        loss = sum(1 for b, r, g in zip(base_rk, new_rk, golds) if (g in b[:k]) and (g not in r[:k]))
        out[f"Hit@{k}"] = {"gain": gain, "loss": loss, "net": gain - loss, "p_val_diagnostic": binom_two_sided(gain, loss)}
    up = sum(
        1 for b, r, g in zip(base_rk, new_rk, golds)
        if ((1 / (r.index(g) + 1)) if g in r else 0.0) > ((1 / (b.index(g) + 1)) if g in b else 0.0)
    )
    dn = sum(
        1 for b, r, g in zip(base_rk, new_rk, golds)
        if ((1 / (r.index(g) + 1)) if g in r else 0.0) < ((1 / (b.index(g) + 1)) if g in b else 0.0)
    )
    out["MRR_sign"] = {"up": up, "down": dn, "p_val_diagnostic": binom_two_sided(up, dn)}
    return out


def fmt_row(label: str, m: dict, n: int) -> str:
    c = {k: round(m[f"Hit@{k}"] * n) for k in (1, 3, 5, 10)}
    return (
        f"| {label} | {m['MRR']:.3f} | {m['Hit@1']:.3f} ({c[1]}) | "
        f"{m['Hit@3']:.3f} ({c[3]}) | {m['Hit@5']:.3f} ({c[5]}) | {m['Hit@10']:.3f} ({c[10]}) |"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
    ap.add_argument("--train", type=Path, default=Path("data/finetune/train_pairs.jsonl"))
    ap.add_argument("--val", type=Path, default=Path("data/finetune/val_candidates.jsonl"))
    ap.add_argument("--out", type=Path, default=Path("eval/results/reranker_finetune_val.json"))
    ap.add_argument("--save-dir", type=Path, default=Path("models/reranker_best"))
    ap.add_argument("--lrs", type=float, nargs="+", default=[1e-5, 2e-5, 3e-5])
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--eval-batch-size", type=int, default=64)
    ap.add_argument("--max-length", type=int, default=512)
    ap.add_argument("--weight-decay", type=float, default=0.01)
    ap.add_argument("--warmup-ratio", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}" + (f" ({torch.cuda.get_device_name(0)})" if device.type == "cuda" else ""))
    set_seed(args.seed)

    train_rows = load_jsonl(args.train)
    val_rows = load_jsonl(args.val)
    n_val = len(val_rows)
    golds = [r["gold_id"] for r in val_rows]
    rrf10_m = evaluate_rankings([r["rrf10_ids"] for r in val_rows], golds)
    rrf20_m = evaluate_rankings([r["rrf20_ids"] for r in val_rows], golds)
    print(f"Train pairs: {len(train_rows)} (pos={sum(r['label']==1 for r in train_rows)}, neg={sum(r['label']==0 for r in train_rows)})")
    print(f"Val queries: {n_val}")

    tokenizer = AutoTokenizer.from_pretrained(args.model)

    def collate_fn(batch: list[dict]):
        enc = tokenizer(
            [b["query"] for b in batch],
            [b["text"] for b in batch],
            padding=True,
            truncation="only_second",
            max_length=args.max_length,
            return_tensors="pt",
        )
        labels = torch.tensor([float(b["label"]) for b in batch], dtype=torch.float32)
        return enc, labels

    # Эпоха 0: базовая предобученная модель на тех же кандидатах val
    print("\n[Epoch 0] Оценка базовой модели...", flush=True)
    base_model = AutoModelForSequenceClassification.from_pretrained(args.model).to(device)
    base_m10, base_m20, base_rk10, base_rk20 = score_val(
        base_model, tokenizer, val_rows, device, args.max_length, args.eval_batch_size
    )
    print("| вариант | MRR | Hit@1 (cnt) | Hit@3 (cnt) | Hit@5 (cnt) | Hit@10 (cnt) |")
    print("|---|---|---|---|---|---|")
    print(fmt_row("rrf 0.2:0.8 top-10", rrf10_m, n_val))
    print(fmt_row("rrf 0.2:0.8 top-20", rrf20_m, n_val))
    print(fmt_row("base ep0 top-10", base_m10, n_val))
    print(fmt_row("base ep0 top-20", base_m20, n_val))
    del base_model
    gc.collect()
    if device.type == "cuda":
        torch.cuda.empty_cache()

    runs = []
    best_key = (-1.0, -1.0)
    best_info = None
    best_rk10 = None
    best_rk20 = None
    loss_fn = torch.nn.BCEWithLogitsLoss()
    use_fp16 = device.type == "cuda"
    no_decay = ("bias", "LayerNorm.weight", "LayerNorm.bias", "layer_norm.weight", "layer_norm.bias")

    for lr in args.lrs:
        print(f"\n=== Обучение lr={lr:.0e}, epochs={args.epochs} ===", flush=True)
        set_seed(args.seed)
        gen = torch.Generator()
        gen.manual_seed(args.seed)
        loader = DataLoader(
            PairDataset(train_rows),
            batch_size=args.batch_size,
            shuffle=True,
            generator=gen,
            collate_fn=collate_fn,
            num_workers=0,
        )

        model = AutoModelForSequenceClassification.from_pretrained(args.model).to(device)
        param_groups = [
            {"params": [p for n, p in model.named_parameters() if not any(nd in n for nd in no_decay)], "weight_decay": args.weight_decay},
            {"params": [p for n, p in model.named_parameters() if any(nd in n for nd in no_decay)], "weight_decay": 0.0},
        ]
        optimizer = AdamW(param_groups, lr=lr)
        total_steps = len(loader) * args.epochs
        warmup_steps = int(total_steps * args.warmup_ratio)
        scheduler = get_linear_schedule_with_warmup(optimizer, warmup_steps, total_steps)
        scaler = torch.amp.GradScaler("cuda", enabled=use_fp16)

        for epoch in range(1, args.epochs + 1):
            t0 = time.perf_counter()
            model.train()
            loss_sum = 0.0
            n_seen = 0
            for enc, labels in loader:
                enc = {k: v.to(device, non_blocking=True) for k, v in enc.items()}
                labels = labels.to(device, non_blocking=True)
                optimizer.zero_grad(set_to_none=True)
                with torch.amp.autocast("cuda", dtype=torch.float16, enabled=use_fp16):
                    logits = model(**enc).logits.squeeze(-1)
                    loss = loss_fn(logits, labels)
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()

                bs = labels.size(0)
                loss_sum += loss.item() * bs
                n_seen += bs

            train_loss = loss_sum / max(1, n_seen)
            m10, m20, rk10, rk20 = score_val(
                model, tokenizer, val_rows, device, args.max_length, args.eval_batch_size
            )
            dt = time.perf_counter() - t0
            rec = {
                "lr": lr,
                "epoch": epoch,
                "train_loss": round(train_loss, 5),
                "elapsed_s": round(dt, 1),
                "top10": m10,
                "top20": m20,
            }
            runs.append(rec)
            h3_10 = round(m10["Hit@3"] * n_val)
            h3_20 = round(m20["Hit@3"] * n_val)
            print(
                f"  ep{epoch} ({dt:.1f}s) loss={train_loss:.4f} | "
                f"top-10 MRR={m10['MRR']:.3f} Hit@3={h3_10} | "
                f"top-20 MRR={m20['MRR']:.3f} Hit@3={h3_20}",
                flush=True,
            )

            key = (m20["MRR"], m20["Hit@3"])
            if key > best_key:
                best_key = key
                best_info = rec
                best_rk10 = rk10
                best_rk20 = rk20
                args.save_dir.mkdir(parents=True, exist_ok=True)
                model.save_pretrained(args.save_dir)
                tokenizer.save_pretrained(args.save_dir)

        del model, optimizer, scheduler, scaler, loader
        gc.collect()
        if device.type == "cuda":
            torch.cuda.empty_cache()

    print("\n=== Итоговая таблица на val (n=205) ===")
    print("| вариант | MRR | Hit@1 (cnt) | Hit@3 (cnt) | Hit@5 (cnt) | Hit@10 (cnt) |")
    print("|---|---|---|---|---|---|")
    print(fmt_row("rrf 0.2:0.8 top-10", rrf10_m, n_val))
    print(fmt_row("rrf 0.2:0.8 top-20", rrf20_m, n_val))
    print(fmt_row("base ep0 top-10", base_m10, n_val))
    print(fmt_row("base ep0 top-20", base_m20, n_val))
    for r in runs:
        print(fmt_row(f"ft lr={r['lr']:.0e} ep{r['epoch']} (top-10)", r["top10"], n_val))
        print(fmt_row(f"ft lr={r['lr']:.0e} ep{r['epoch']} (top-20)", r["top20"], n_val))

    cmp10 = compare_rankings(base_rk10, best_rk10, golds)
    cmp20 = compare_rankings(base_rk20, best_rk20, golds)
    print(f"\nЛучший дообученный (по top-20 MRR): lr={best_info['lr']:.0e}, epoch={best_info['epoch']}")
    print("Сравнение best_ft vs base_ep0 [справочно на val]:")
    for name, cmp_d in (("top-10", cmp10), ("top-20", cmp20)):
        print(f"  {name}:")
        for k in ("Hit@1", "Hit@3", "Hit@5"):
            d = cmp_d[k]
            print(f"    {k}: +{d['gain']} / -{d['loss']} (нетто {d['net']:+d}), p={d['p_val_diagnostic']:.4f}")
        dm = cmp_d["MRR_sign"]
        print(f"    MRR (знаковый): +{dm['up']} / -{dm['down']}, p={dm['p_val_diagnostic']:.4f}")

    beats_mrr20 = best_info["top20"]["MRR"] > base_m20["MRR"]
    beats_h3_20 = round(best_info["top20"]["Hit@3"] * n_val) > round(base_m20["Hit@3"] * n_val)
    print(
        f"\nВердикт vs base ep0 (top-20): MRR {base_m20['MRR']:.3f} -> {best_info['top20']['MRR']:.3f} "
        f"({'ЛУЧШЕ' if beats_mrr20 else 'НЕ ЛУЧШЕ'}), Hit@3 {round(base_m20['Hit@3']*n_val)} -> "
        f"{round(best_info['top20']['Hit@3']*n_val)} ({'ЛУЧШЕ' if beats_h3_20 else 'НЕ ЛУЧШЕ'})"
    )

    payload = {
        "split": "val",
        "n": n_val,
        "base_model": args.model,
        "device": str(device) + (f" ({torch.cuda.get_device_name(0)})" if device.type == "cuda" else ""),
        "hyperparams": {
            "seed": args.seed,
            "lrs": args.lrs,
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "max_length": args.max_length,
            "truncation": "only_second",
            "loss": "BCEWithLogitsLoss",
            "weight_decay": args.weight_decay,
            "warmup_ratio": args.warmup_ratio,
            "train_pairs": len(train_rows),
            "train_pos": sum(r["label"] == 1 for r in train_rows),
            "train_neg": sum(r["label"] == 0 for r in train_rows),
        },
        "selection_rule": "max MRR on top-20 (tie-break: Hit@3 on top-20), evaluated strictly on val",
        "rrf_baseline": {"top10": rrf10_m, "top20": rrf20_m},
        "pretrained_epoch0": {"top10": base_m10, "top20": base_m20},
        "runs": runs,
        "best_finetuned": best_info,
        "compare_best_vs_base_val_diagnostic": {"top10": cmp10, "top20": cmp20},
        "beats_base_top20_mrr": beats_mrr20,
        "beats_base_top20_hit3": beats_h3_20,
        "date": time.strftime("%Y-%m-%d %H:%M"),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nZapisano {args.out} (чекпоинт: {args.save_dir})")


if __name__ == "__main__":
    main()
