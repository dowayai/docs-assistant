import json
from pathlib import Path

from src.ingest import strip_repeated_lines


def test_manual_questions_are_well_formed():
    rows = [json.loads(l) for l in Path("eval/manual_idanrv.jsonl").read_text(encoding="utf-8").splitlines() if l]
    assert len(rows) >= 10 and len({r["id"] for r in rows}) == len(rows)
    for r in rows:
        assert r["kind"] in {"answerable", "unanswerable", "off_topic"} and r["question"].endswith("?")
        assert (r["kind"] == "answerable") == bool(r["gold_pages"]) and all(1 <= p <= 7 for p in r["gold_pages"])


def test_strip_repeated_page_headers():
    h = "Silent Auction Management System | System Requirements"
    pages = [f"{h}\nTreść strony {i}" for i in range(5)]
    assert all(h not in p for p in strip_repeated_lines(pages))
    assert strip_repeated_lines(pages)[2] == "Treść strony 2"
