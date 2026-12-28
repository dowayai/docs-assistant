import json

from src import dataset
from src.ingest import Chunk

LONG = " ".join(["dokumentacja"] * 60)


def _chunks(n_files=10, per_file=3):
    return [Chunk(f"{LONG} {f}-{i}", f"f{f}.md", f"S{i}") for f in range(n_files) for i in range(per_file)]


FAKE = lambda p: json.dumps({"answerable": ["Jak skonfigurować kolekcję w Chroma?", "Jak dodać dokumenty do bazy?"],
                             "unanswerable": ["Jak wdrożyć Chroma w chmurze AWS?"]})


def test_parse_llm_json_handles_fences_and_garbage():
    ok = dataset.parse_llm_json('```json\n{"answerable": ["Jak to działa w praktyce?"], "unanswerable": []}\n```')
    assert ok and ok["answerable"] and dataset.parse_llm_json("brak json") is None
    assert dataset.parse_llm_json('{"answerable": ["za krótkie"]}') is None


def test_generate_is_resumable(tmp_path):
    out = tmp_path / "raw.jsonl"
    assert dataset.generate_raw(_chunks(), FAKE, out, log=lambda *_: None) == 30
    assert dataset.generate_raw(_chunks(), FAKE, out, log=lambda *_: None) == 0  # nic nowego


def test_nfr05_split_is_by_document_without_leakage(tmp_path):
    out = tmp_path / "raw.jsonl"
    dataset.generate_raw(_chunks(), FAKE, out, log=lambda *_: None)
    recs = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    rows = dataset.make_rows(recs)
    srcs = {sp: {r["source"] for r in rs if r["source"]} for sp, rs in rows.items()}
    assert not (srcs["train"] & srcs["test"]) and not (srcs["train"] & srcs["val"]) and not (srcs["val"] & srcs["test"])
    q = {sp: {r["query"] for r in rs if r["kind"] == "off_topic"} for sp, rs in rows.items()}
    assert not (q["train"] & q["test"])
    assert {r["kind"] for r in rows["train"]} == {"answerable", "same_topic_unanswerable", "off_topic"}


def test_verify_drops_questions_answered_elsewhere():
    rec = {"chunk_id": "c", "unanswerable": ["Jaki jest limit forków?", "Ile kosztuje plan Enterprise?"]}
    search = lambda q, k: [{"text": "limit forków to 256" if "limit" in q else "brak informacji"}]
    llm = lambda p: '{"answered": true}' if "256" in p else '{"answered": false}'
    out = dataset.verify_record(rec, search, llm)
    assert out["unanswerable"] == ["Ile kosztuje plan Enterprise?"] and len(out["unanswerable_dropped"]) == 1
    assert dataset.verify_record(rec, search, lambda p: "bełkot")["unanswerable"] == []  # niejasne => odrzucone


def test_generate_refuses_to_mix_old_and_new_chunking(tmp_path):
    import pytest
    out = tmp_path / "raw.jsonl"
    dataset.generate_raw(_chunks(2, 2), FAKE, out, log=lambda *_: None)
    other = [Chunk(LONG + " inny podział", "x.md", "S")]
    with pytest.raises(ValueError):
        dataset.generate_raw(other, FAKE, out, log=lambda *_: None)


def test_error_triggers_pause_not_a_race(tmp_path, monkeypatch):
    pauses = []
    monkeypatch.setattr(dataset.time, "sleep", lambda s: pauses.append(s))

    def boom(prompt):
        raise RuntimeError("429")

    dataset.generate_raw(_chunks(1, 2), boom, tmp_path / "raw.jsonl", log=lambda *_: None, error_sleep=7)
    assert pauses == [7, 7]


def test_dedupe_removes_near_duplicate_questions():
    recs = [{"chunk_id": "a", "source": "m.mdx", "answerable": ["Jak zdobyć klucz API w Chroma Cloud?"],
             "unanswerable": ["Jaki jest limit zapytań na minutę w Chroma MCP?"]},
            {"chunk_id": "b", "source": "m.mdx", "answerable": ["Jak zdobyć klucz API w Chroma Cloud?"],
             "unanswerable": ["Jaki jest limit zapytań na minutę w serwerze Chroma MCP?", "Ile kosztuje plan Team?"]}]
    out, dropped = dataset.dedupe_records(recs)
    assert dropped == 2 and out[1]["unanswerable"] == ["Ile kosztuje plan Team?"] and out[1]["answerable"] == []


def test_daily_quota_stops_generation_instead_of_spinning(tmp_path, monkeypatch):
    from src.llm_providers import DailyQuotaExceeded
    pauses = []
    monkeypatch.setattr(dataset.time, "sleep", lambda s: pauses.append(s))
    calls = []

    def llm(prompt):
        calls.append(1)
        raise DailyQuotaExceeded("limit")

    n = dataset.generate_raw(_chunks(3, 3), llm, tmp_path / "raw.jsonl", log=lambda *_: None)
    assert n == 0 and len(calls) == 1 and pauses == []
