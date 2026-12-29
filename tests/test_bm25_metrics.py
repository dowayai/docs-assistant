from src.bm25 import BM25
from src.metrics import evaluate, reciprocal_rank, rrf, threshold_sweep

DOCS = ["chroma collection stores embeddings", "streamlit builds user interfaces", "bm25 ranks documents by words"]


def test_bm25_finds_matching_document():
    bm = BM25().fit(DOCS, ["a", "b", "c"])
    assert bm.search("how to build streamlit interfaces", 3)[0][0] == "b"
    assert bm.search("zzz nothing", 3) == []


def test_metrics():
    assert reciprocal_rank(["x", "g"], "g") == 0.5
    m = evaluate([["g", "x"], ["x", "y", "g"], ["x"]], ["g", "g", "g"], ks=(1, 3))
    assert m["Hit@1"] == 1 / 3 and m["Hit@3"] == 2 / 3 and abs(m["MRR"] - (1 + 1 / 3) / 3) < 1e-9


def test_rrf_and_threshold():
    assert rrf([["a", "b"], ["b", "a"], ["b", "c"]])[0] == "b"
    s = threshold_sweep([0.2, 0.3], [0.5, 0.6], [0.25, 0.4, 0.7])
    assert s[1]["precision"] == 1.0 and s[1]["recall"] == 1.0 and s[2]["accepted_negatives"] == 1.0


def test_rrf_weighted_and_tiebreak():
    import pytest

    # wagi 0.2:0.8 preferują pierwszy wynik drugiego rankingu (wektorowego)
    assert rrf([["bm_top", "vec_top"], ["vec_top", "bm_top"]], weights=[0.2, 0.8]) == ["vec_top", "bm_top"]
    # waga 0 ignoruje pierwszy ranking
    assert rrf([["only_bm"], ["only_vec"]], weights=[0.0, 1.0]) == ["only_vec"]
    # remisy sortowane deterministycznie po id niezależnie od kolejności list
    assert rrf([["b", "a"], ["a", "b"]]) == ["a", "b"]
    assert rrf([["a", "b"], ["b", "a"]]) == ["a", "b"]
    with pytest.raises(ValueError):
        rrf([["a"], ["b"]], weights=[0.5])


def test_store_search_tiebreak(monkeypatch):
    from src import store

    class _FakeCol:
        def count(self):
            return 2

        def query(self, query_embeddings, n_results):
            return {
                "ids": [["z_id", "a_id"]],
                "documents": [["doc z", "doc a"]],
                "distances": [[0.2, 0.2]],
                "metadatas": [[{"source": "s", "section": "1"}, {"source": "s", "section": "1"}]],
            }

    monkeypatch.setattr(store, "collection", lambda: _FakeCol())
    monkeypatch.setattr(store, "embed_query", lambda q: [0.0])
    assert [h["id"] for h in store.search("q", 2)] == ["a_id", "z_id"]
