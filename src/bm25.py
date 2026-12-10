"""Własna implementacja BM25 (NumPy) – klasyczna baza porównawcza dla wyszukiwania wektorowego."""
import math
import re
from collections import Counter, defaultdict

import numpy as np

_TOKEN = re.compile(r"\w+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class BM25:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b

    def fit(self, texts: list[str], ids: list[str]) -> "BM25":
        self.ids = ids
        docs = [Counter(tokenize(t)) for t in texts]
        self.doc_len = np.array([sum(d.values()) for d in docs], dtype=float)
        self.avg_len = float(self.doc_len.mean()) if len(docs) else 0.0
        df = Counter()
        self.postings = defaultdict(list)  # słowo -> [(indeks dokumentu, częstość)]
        for i, d in enumerate(docs):
            df.update(d.keys())
            for w, f in d.items():
                self.postings[w].append((i, f))
        n = len(docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
        return self

    def scores(self, query: str) -> np.ndarray:
        s = np.zeros(len(self.ids))
        for w in set(tokenize(query)):
            if w not in self.idf:
                continue
            for i, f in self.postings[w]:
                norm = f + self.k1 * (1 - self.b + self.b * self.doc_len[i] / self.avg_len)
                s[i] += self.idf[w] * f * (self.k1 + 1) / norm
        return s

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        s = self.scores(query)
        top = np.argsort(-s)[:k]
        return [(self.ids[i], float(s[i])) for i in top if s[i] > 0]
