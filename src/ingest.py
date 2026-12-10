"""FR-01, FR-02: wczytywanie dokumentów i podział na fragmenty."""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from src.config import CHUNK_MAX_CHARS, CHUNK_OVERLAP

SUPPORTED = {".md", ".mdx", ".txt", ".pdf"}


@dataclass
class Chunk:
    text: str
    source: str
    section: str

    @property
    def id(self) -> str:
        """Deterministyczny identyfikator (NFR-02) – wspólny dla bazy i zbioru danych."""
        return hashlib.sha1(f"{self.source}|{self.section}|{self.text}".encode()).hexdigest()


def clean_mdx(text: str) -> str:
    """Usuwa front matter YAML, importy i znaczniki JSX (np. <Icon/>), zostawia treść."""
    title = None
    m = re.match(r"^---\n(.*?)\n---\n", text, flags=re.S)
    if m:
        t = re.search(r"^title:\s*[\"']?(.*?)[\"']?\s*$", m.group(1), flags=re.M)
        title = t.group(1) if t else None
        text = text[m.end():]
    out, in_code = [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
        elif not in_code:
            if re.match(r"^(import|export)\s", line):
                continue
            line = re.sub(r"</?[A-Z][A-Za-z0-9]*[^>]*>", "", line)
        out.append(line)
    body = "\n".join(out)
    return (f"# {title}\n\n{body}" if title else body)


def read_text(path: Path) -> str:
    ext = path.suffix.lower()
    if ext not in SUPPORTED:  # FR-01 AC2
        raise ValueError(f"Nieobsługiwany format: {ext}. Dozwolone: {sorted(SUPPORTED)}")
    if ext == ".pdf":
        from pypdf import PdfReader
        return "\n\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages)
    raw = path.read_text(encoding="utf-8")
    return clean_mdx(raw) if ext == ".mdx" else raw


def _blocks(text: str) -> list[str]:
    """Akapity oddzielone pustą linią; blok kodu (```...```) jest jednym blokiem."""
    blocks, cur, in_code = [], [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
        if not line.strip() and not in_code:
            if cur:
                blocks.append("\n".join(cur))
                cur = []
        else:
            cur.append(line)
    if cur:
        blocks.append("\n".join(cur))
    return blocks


def _split_chars(text: str, max_chars: int, overlap: int) -> list[str]:
    """Dzieli długi tekst bez akapitów (np. PDF): tnie na końcu zdania/punktora/słowa, nie w środku słowa."""
    parts, start, n = [], 0, len(text)
    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            w = text[start:end]
            cands = [w.rfind(". ") + 1, w.rfind("• "), w.rfind("\n")]
            cut = max(cands)
            if cut < max_chars * 0.6:
                cut = w.rfind(" ")
            if cut > 0:
                end = start + cut
        piece = text[start:end].strip()
        if piece:
            parts.append(piece)
        if end >= n:
            break
        sp = text.find(" ", max(end - overlap, start + 1))  # następny fragment zaczyna się od początku słowa
        start = sp + 1 if 0 <= sp < end else end
    return parts


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    """Pakuje całe akapity/bloki kodu do limitu; tylko zbyt duży pojedynczy blok dzieli po znakach."""
    if len(text) <= max_chars:
        return [text]
    parts, cur = [], ""
    for b in _blocks(text):
        if len(b) > max_chars:
            if cur:
                parts.append(cur)
                cur = ""
            parts += _split_chars(b, max_chars, overlap)
        elif not cur:
            cur = b
        elif len(cur) + 2 + len(b) <= max_chars:
            cur += "\n\n" + b
        else:
            parts.append(cur)
            cur = b
    if cur:
        parts.append(cur)
    return parts


def chunk_text(text: str, source: str, max_chars: int = CHUNK_MAX_CHARS,
               overlap: int = CHUNK_OVERLAP) -> list[Chunk]:
    """Dzieli wg nagłówków Markdown (z pominięciem bloków kodu); długie sekcje – z zakładką."""
    sections, current, path = [], [], ["(początek)"]
    stack: list[tuple[int, str]] = []
    in_code = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
        m = None if in_code else re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            if "".join(current).strip():
                sections.append((" > ".join(path), "\n".join(current).strip()))
            level, title = len(m.group(1)), m.group(2).strip()
            stack = [s for s in stack if s[0] < level] + [(level, title)]
            path = [t for _, t in stack]
            current = []
        else:
            current.append(line)
    if "".join(current).strip():
        sections.append((" > ".join(path), "\n".join(current).strip()))
    return [Chunk(part, source, sec)
            for sec, body in sections
            for part in _split_long(body, max_chars, overlap)]


def strip_repeated_lines(pages: list[str]) -> list[str]:
    """Usuwa linie powtarzające się na większości stron (nagłówki/stopki), np. tytuł dokumentu."""
    if len(pages) < 3:
        return pages
    from collections import Counter
    cnt = Counter(l for p in pages for l in {x.strip() for x in p.splitlines()} if len(l) > 10)
    common = {l for l, c in cnt.items() if c >= 0.6 * len(pages)}
    return ["\n".join(x for x in p.splitlines() if x.strip() not in common).strip() for p in pages]


def load_file(path: Path, source: str | None = None) -> list[Chunk]:
    src = source or path.name
    if path.suffix.lower() == ".pdf":  # PDF nie ma nagłówków – sekcją jest numer strony
        from pypdf import PdfReader
        pages = strip_repeated_lines([(pg.extract_text() or "").strip() for pg in PdfReader(str(path)).pages])
        out = []
        for i, t in enumerate(pages, 1):
            if t:
                out += [Chunk(part, src, f"str. {i}") for part in _split_long(t, CHUNK_MAX_CHARS, CHUNK_OVERLAP)]
        return out
    return chunk_text(read_text(path), source=src)


def load_dir(root: Path) -> list[Chunk]:
    """Wszystkie obsługiwane pliki z katalogu; source = ścieżka względna (POSIX)."""
    chunks = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in SUPPORTED:
            chunks += load_file(p, source=p.relative_to(root).as_posix())
    return chunks
