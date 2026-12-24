"""Macierz śledzenia: wymaganie -> weryfikacja -> czy w testach jest odwołanie do identyfikatora.

  python -m scripts.traceability            # wypisuje tabelę i zapisuje specs/04-traceability.md
"""
import re
from pathlib import Path

SPEC = Path("specs/01-spec.md")
OUT = Path("specs/04-traceability.md")


def parse_spec(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        b = re.match(r"^- \*{0,2}(NFR-\d+)", line)  # wymagania niefunkcjonalne zapisane jako punktory
        if b:
            rows.append({"id": b.group(1), "priority": "MUST" if "NFR-04" == b.group(1) else "–", "removed": False,
                         "verify": line[2:].strip()[:90]})
            continue
        m = re.match(r"^\|\s*((?:N?FR)-\d+)\s*\|(.*)$", line)
        if not m:
            continue
        cells = [c.strip() for c in m.group(2).split("|")]
        rows.append({"id": m.group(1), "priority": cells[0] if cells else "", "removed": "usunięte" in line,
                     "verify": cells[-2] if len(cells) >= 2 else ""})
    return rows


def coverage(row: dict, test_texts: dict[str, str]) -> str:
    if row["removed"]:
        return "usunięte"
    pat = re.compile(rf"(?<![A-Za-z]){re.escape(row['id'])}(?!\d)")
    tests = [name for name, t in test_texts.items() if pat.search(t)]
    declared = re.findall(r"tests/[\w./]+\.py", row["verify"])
    missing = [d for d in declared if not Path(d).exists()]
    if tests and not missing:
        return "test: " + ", ".join(sorted(Path(n).name for n in tests))
    if "eval/" in row["verify"] or "scenariusz" in row["verify"] or "przegląd" in row["verify"]:
        return "eval/ręcznie (do wykonania)"
    return "BRAK weryfikacji" + (f" (brak plików: {missing})" if missing else "")


def build() -> str:
    test_texts = {str(p): p.read_text(encoding="utf-8") for p in Path("tests").glob("test_*.py")}
    rows = parse_spec(SPEC.read_text(encoding="utf-8"))
    lines = ["# Macierz śledzenia (generowana: `python -m scripts.traceability`)", "",
             "| Wymaganie | Priorytet | Weryfikacja w specyfikacji | Stan |", "|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['priority']} | {r['verify']} | {coverage(r, test_texts)} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    md = build()
    OUT.write_text(md, encoding="utf-8")
    print(md)
