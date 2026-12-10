import pytest
from pathlib import Path

from src.ingest import chunk_text, clean_mdx, read_text

MD = "# Instalacja\nKrok 1.\n\n## Linux\nsudo apt install x\n\n## Windows\n" + ("x" * 3000)


def test_fr02_metadata_and_max_size():  # FR-02 AC1, AC2
    chunks = chunk_text(MD, "doc.md", max_chars=1200, overlap=100)
    assert all(len(c.text) <= 1200 for c in chunks)
    assert all(c.source == "doc.md" and c.section for c in chunks)
    assert any(c.section == "Instalacja > Linux" for c in chunks)


def test_fr02_hash_in_code_block_is_not_heading():
    md = "# Tytuł\nTekst\n```bash\n# to jest komentarz\necho 1\n```\n"
    assert {c.section for c in chunk_text(md, "a.md")} == {"Tytuł"}


def test_fr01_unsupported_format(tmp_path: Path):  # FR-01 AC2
    f = tmp_path / "a.docx"
    f.write_text("x")
    with pytest.raises(ValueError):
        read_text(f)


def test_fr01_mdx_is_cleaned(tmp_path: Path):  # FR-01 AC1 (MDX)
    raw = '---\ntitle: "Zbiory"\n---\nimport X from "y"\n<Note>Ważne</Note> tekst <Icon icon="check" />\n```py\n<Keep/>\n```\n'
    out = clean_mdx(raw)
    assert out.startswith("# Zbiory") and "Ważne tekst" in out and "import" not in out and "<Keep/>" in out
    f = tmp_path / "a.mdx"
    f.write_text(raw, encoding="utf-8")
    assert "Ważne" in read_text(f)


def test_fr02_code_block_is_not_split_mid_block():
    code = "```python\n" + "\n".join(f"line_{i} = {i}" for i in range(40)) + "\n```"
    md = "# T\n" + ("Tekst wprowadzający. " * 30) + "\n\n" + code + "\n\n" + ("Koniec. " * 60)
    chunks = chunk_text(md, "a.md", max_chars=900, overlap=50)
    assert len(chunks) >= 2
    assert all(c.text.count("```") % 2 == 0 for c in chunks)


def test_fr02_plain_text_is_not_cut_mid_word():  # PDF bez akapitów
    words = [f"slowo{i}" for i in range(400)]
    text = " ".join(words)
    from src.ingest import _split_long
    parts = _split_long(text, 300, 60)
    assert len(parts) > 3 and all(len(p) <= 300 for p in parts)
    allowed = set(words)
    assert all(p.split()[0] in allowed and p.split()[-1] in allowed for p in parts)
