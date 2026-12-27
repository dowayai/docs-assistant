import numpy as np

from src import config, store
from src.ingest import Chunk


def test_sync_index_removes_stale_and_adds_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CHROMA_DIR", str(tmp_path / "chroma"))
    monkeypatch.setattr(store, "embed_passages", lambda texts: [list(np.ones(4) / 2) for _ in texts])
    old = [Chunk("stary tekst " * 5, "a.md", "S"), Chunk("drugi stary " * 5, "a.md", "T")]
    store.add_chunks(old)
    new = [old[0], Chunk("nowy tekst " * 5, "a.md", "U")]
    assert store.sync_index(new) == {"removed": 1, "added": 1}
    assert set(store.collection().get(include=[])["ids"]) == {c.id for c in new}
