"""Pobiera dokumentację Chroma (Apache-2.0) do data/docs/chroma i zapisuje wersję (powtarzalność, NFR-05)."""
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = "https://github.com/chroma-core/chroma.git"
DIRS = ["docs", "guides", "reference", "cloud", "integrations"]  # w docs/mintlify/
OUT = Path("data/docs/chroma")


def run(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        run("git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", REPO, tmp)
        run("git", "sparse-checkout", "set", "docs/mintlify", cwd=tmp)
        commit = run("git", "rev-parse", "HEAD", cwd=tmp)
        base = Path(tmp) / "docs" / "mintlify"
        if OUT.exists():
            shutil.rmtree(OUT)
        n = 0
        for d in DIRS:
            for p in (base / d).rglob("*"):
                if p.suffix in {".md", ".mdx"} and p.is_file():
                    dst = OUT / p.relative_to(base)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p, dst)
                    n += 1
    (OUT / "SOURCE.txt").write_text(f"{REPO}\ncommit: {commit}\nlicense: Apache-2.0\nfiles: {n}\n", encoding="utf-8")
    print(f"Skopiowano {n} plików (commit {commit[:10]}) -> {OUT}")


if __name__ == "__main__":
    main()
