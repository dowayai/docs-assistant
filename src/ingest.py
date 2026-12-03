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


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    parts, start = [], 0
    while start < len(text):
        parts.append(text[start:start + max_chars])
        start += max_chars - overlap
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


def load_file(path: Path, source: str | None = None) -> list[Chunk]:
    return chunk_text(read_text(path), source=source or path.name)
