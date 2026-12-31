"""Trening i ewaluacja klasyfikatora bramki FR-10 (GroupKFold po source, bez test.jsonl)."""
import argparse, json, numpy as np
from pathlib import Path
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def load_split(path: Path):
    rows = [json.loads(l) for l in path.read_text("utf-8").splitlines() if l.strip()]
    keys = sorted(rows[0]["features"].keys())
    X = np.array([[r["features"][k] for k in keys] for r in rows], dtype=np.float64)
    y = np.array([int(r["label"]) for r in rows], dtype=np.int64)
    groups = np.array([r.get("source") or "" for r in rows])
    kinds = np.array([r.get("kind") or "" for r in rows])
    return rows, keys, X, y, groups, kinds


def pick_threshold(y_true, probs, metric="macro_f1"):
    ths = np.linspace(0.10, 0.90, 81)
    best_t, best_s = 0.50, -1.0
    for t in ths:
        pred = (probs >= t).astype(int)
        score = (
            f1_score(y_true, pred, average="macro")
            if metric == "macro_f1"
            else f1_score(y_true, pred)
        )
        if score > best_s:
            best_t, best_s = float(t), float(score)
    return best_t, best_s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="", help="np. _ce dla fr10_train_ce.jsonl")
    ap.add_argument("--metric", choices=["macro_f1", "f1"], default="macro_f1")
    args = ap.parse_args()

    tr_path = Path(f"data/finetune/fr10_train{args.suffix}.jsonl")
    va_path = Path(f"data/finetune/fr10_val{args.suffix}.jsonl")
    _, keys, X_tr, y_tr, g_tr, _ = load_split(tr_path)
    _, _, X_va, y_va, _, k_va = load_split(va_path)
    print(f"Cechy ({len(keys)}): {tr_path.name} | val n={len(y_va)} (pos={y_va.sum()}, neg={(y_va==0).sum()})")

    gkf = GroupKFold(n_splits=5)
    factories = {
        "lr_bal": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced")),
        "lr": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        "hgb": lambda: HistGradientBoostingClassifier(max_depth=4, min_samples_leaf=20, random_state=42),
    }

    for name, fn in factories.items():
        oof = np.zeros(len(y_tr), dtype=np.float64)
        for ti, vi in gkf.split(X_tr, y_tr, g_tr):
            m = fn().fit(X_tr[ti], y_tr[ti])
            oof[vi] = m.predict_proba(X_tr[vi])[:, 1]
        thr, oof_sc = pick_threshold(y_tr, oof, args.metric)

        model = fn().fit(X_tr, y_tr)
        p_va = model.predict_proba(X_va)[:, 1]
        pred = (p_va >= thr).astype(int)
        cm = confusion_matrix(y_va, pred)
        off_ref = int((pred[k_va == "off_topic"] == 0).sum())
        off_tot = int((k_va == "off_topic").sum())
        same_ref = int((pred[k_va == "same_topic_unanswerable"] == 0).sum())
        same_tot = int((k_va == "same_topic_unanswerable").sum())

        print(
            f"{name:6s} | thr={thr:.2f} (oof {args.metric}={oof_sc:.3f}) "
            f"| ROC={roc_auc_score(y_va, p_va):.3f} PR={average_precision_score(y_va, p_va):.3f} "
            f"| P={precision_score(y_va, pred):.3f} R={recall_score(y_va, pred):.3f} "
            f"F1={f1_score(y_va, pred):.3f} macroF1={f1_score(y_va, pred, average='macro'):.3f} "
            f"| ref off={off_ref}/{off_tot} same={same_ref}/{same_tot}"
        )
        print(f"       CM [TN FP; FN TP]: {cm.tolist()}")


if __name__ == "__main__":
    main()