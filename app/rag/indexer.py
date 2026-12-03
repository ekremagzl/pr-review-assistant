"""Bir reponun belirli bir commit'teki halini indeksler: .py dosyaları → parçalar → vektörler → store.

Hangi hal indekslenir? PR'ın hedef dalındaki (base) hal. PR'ın kendi değişiklikleri zaten diff'te;
değişen dosyaların yeni hali getirme sırasında ayrıca verilir (retriever.py).
"""

import io
import logging
import tarfile
import time
from pathlib import Path, PurePosixPath

from app.rag.chunker import Chunk, chunk_source
from app.rag.embedder import OllamaEmbedder, chunk_text
from app.rag.store import Store

logger = logging.getLogger("pr-review")

# İndekse alınmayan klasörler: bağımlılıklar, derleme çıktıları ve testler.
# Testler çoğu zaman ilgisiz örnek kodla bağlamı doldurur; gerekirse ileride ayrı bir seçenek olur.
SKIP_DIRS = {".git", ".venv", "venv", "env", "node_modules", "__pycache__", "build", "dist", "site-packages",
             "tests", "test", "docs", "examples", ".tox", ".mypy_cache", "migrations"}
MAX_FILE_BYTES = 300_000  # üretilmiş dev dosyaları atla


def _wanted(path: str) -> bool:
    p = PurePosixPath(path)
    if p.suffix != ".py" or p.name.startswith("test_") or p.name.endswith("_test.py"):
        return False
    return not any(part in SKIP_DIRS for part in p.parts[:-1])


def python_files_from_dir(root: str | Path) -> dict[str, str]:
    root = Path(root)
    files = {}
    for f in sorted(root.rglob("*.py")):
        rel = f.relative_to(root).as_posix()
        if _wanted(rel) and f.stat().st_size <= MAX_FILE_BYTES:
            files[rel] = f.read_text(encoding="utf-8", errors="replace")
    return files


def python_files_from_tarball(data: bytes) -> dict[str, str]:
    """GitHub'ın tarball'ı: tüm yollar "owner-repo-sha/" ile başlar; bu ilk klasör atılır."""
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for m in tar.getmembers():
            if not m.isfile() or m.size > MAX_FILE_BYTES:
                continue
            rel = "/".join(m.name.split("/")[1:])
            if rel and _wanted(rel):
                fh = tar.extractfile(m)
                if fh is not None:
                    files[rel] = fh.read().decode("utf-8", errors="replace")
    return files


def index_files(store: Store, embedder: OllamaEmbedder, repo: str, commit: str, files: dict[str, str]) -> int:
    """Dosyaları parçalara bölüp vektörleriyle store'a yazar. Bu repo-commit zaten indeksliyse atlar.
    Döndürdüğü değer parça sayısıdır (atlandıysa -1)."""
    if store.has_index(repo, commit):
        return -1
    started = time.perf_counter()
    chunks: list[Chunk] = []
    for path, source in files.items():
        chunks.extend(chunk_source(path, source))
    vectors = embedder.embed_documents([chunk_text(c.file, c.name, c.code) for c in chunks]) if chunks else []
    store.add(repo, commit, chunks, vectors)
    logger.info("RAG indeksi: %s@%s, %d dosya, %d parça, %.1f sn",
                repo, commit[:7], len(files), len(chunks), time.perf_counter() - started)
    return len(chunks)
