"""FR-03, FR-04, FR-05: ембедінги і векторна база (Chroma)."""

import chromadb

from src import config
from src.ingest import Chunk

_model = None


def _embedder():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer  # leniwy import: ciężka zależność
        _model = SentenceTransformer(config.EMBEDDING_MODEL)
    return _model


def embed_passages(texts: list[str]) -> list[list[float]]:
    # префікси "passage:" / "query:" — вимога моделей родини e5
    return _embedder().encode([f"passage: {t}" for t in texts], normalize_embeddings=True).tolist()


def embed_query(text: str) -> list[float]:
    return _embedder().encode(f"query: {text}", normalize_embeddings=True).tolist()


def collection():
    client = chromadb.PersistentClient(path=config.CHROMA_DIR)
    return client.get_or_create_collection(config.COLLECTION, metadata={"hnsw:space": "cosine"})


def add_chunks(chunks: list[Chunk]) -> int:
    if not chunks:
        return 0
    # NFR-02: детермінований id => повторна індексація не дублює фрагменти
    ids = [c.id for c in chunks]
    collection().upsert(
        ids=ids,
        documents=[c.text for c in chunks],
        embeddings=embed_passages([c.text for c in chunks]),
        metadatas=[{"source": c.source, "section": c.section} for c in chunks],
    )
    return len(chunks)


def sync_index(chunks: list[Chunk]) -> dict:
    """Doprowadza indeks do aktualnej listy fragmentów: usuwa stare (po zmianie dzielenia) i dodaje brakujące."""
    col = collection()
    wanted = {c.id: c for c in chunks}
    have = set(col.get(include=[])["ids"])
    extra = list(have - wanted.keys())
    for i in range(0, len(extra), 500):
        col.delete(ids=extra[i:i + 500])
    missing = [c for cid, c in wanted.items() if cid not in have]
    for i in range(0, len(missing), 200):
        add_chunks(missing[i:i + 200])
    return {"removed": len(extra), "added": len(missing)}


def search(question: str, k: int = config.TOP_K) -> list[dict]:
    col = collection()
    if col.count() == 0:
        return []
    res = col.query(query_embeddings=[embed_query(question)], n_results=min(k, col.count()))
    hits = [{"id": i, "text": d, "distance": dist, **meta}
            for i, d, dist, meta in zip(res["ids"][0], res["documents"][0], res["distances"][0], res["metadatas"][0])]
    # stabilny porządek przy remisach odległości (nie gwarantuje tego samego zbioru kandydatów HNSW)
    hits.sort(key=lambda h: (h["distance"], h["id"]))
    return hits
