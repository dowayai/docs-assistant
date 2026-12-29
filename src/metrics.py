"""Metryki wyszukiwania i kalibracji progu (rozdział 6)."""


def reciprocal_rank(ranked_ids: list[str], gold: str) -> float:
    for i, x in enumerate(ranked_ids, 1):
        if x == gold:
            return 1.0 / i
    return 0.0


def evaluate(rankings: list[list[str]], golds: list[str], ks=(1, 3, 5, 10)) -> dict:
    """Jeden wzorcowy fragment na pytanie: Recall@k = Hit@k."""
    n = len(golds)
    out = {"n": n, "MRR": sum(reciprocal_rank(r, g) for r, g in zip(rankings, golds)) / n if n else 0.0}
    for k in ks:
        out[f"Hit@{k}"] = sum(g in r[:k] for r, g in zip(rankings, golds)) / n if n else 0.0
    return out


def rrf(rankings: list[list[str]], k: int = 60, weights: list[float] | None = None) -> list[str]:
    """Reciprocal Rank Fusion – łączy kilka rankingów (opcjonalnie ważony; remisy sortowane po id)."""
    if weights is None:
        weights = [1.0] * len(rankings)
    if len(weights) != len(rankings):
        raise ValueError("Liczba wag musi odpowiadać liczbie rankingów.")
    score: dict[str, float] = {}
    for r, w in zip(rankings, weights):
        if w <= 0:
            continue
        for pos, x in enumerate(r, 1):
            score[x] = score.get(x, 0.0) + w / (k + pos)
    return sorted(score, key=lambda x: (-score[x], x))


def threshold_sweep(pos: list[float], neg: list[float], thresholds: list[float]) -> list[dict]:
    """Bramka progowa: akceptuj, gdy najlepsza odległość <= t. pos – pytania z odpowiedzią, neg – bez."""
    rows = []
    for t in thresholds:
        tp = sum(d <= t for d in pos)
        fp = sum(d <= t for d in neg)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / len(pos) if pos else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        rows.append({"threshold": round(t, 3), "precision": prec, "recall": rec, "f1": f1,
                     "accepted_negatives": fp / len(neg) if neg else 0.0})
    return rows
