"""Parçaların ve vektörlerinin saklandığı yer.

İki uygulama aynı arayüzü sağlar:
- PgStore: PostgreSQL + pgvector (bot ve ölçüm). İndeks kalıcıdır; aynı repo-commit ikinci kez indekslenmez.
- MemoryStore: bellekte (testler ve küçük denemeler için, veritabanı gerektirmez).

İki tür sorgu var:
- isimle: "get_user tanımı nerede?" (by_name), "get_user'ı kim çağırıyor?" (callers)
- vektörle: "bu koda en çok benzeyen k parça?" (nearest, kosinüs benzerliği)
"""

import math
from typing import Protocol

from app.rag.chunker import Chunk

EMBED_DIM = 768


class Store(Protocol):
    def has_index(self, repo: str, commit: str) -> bool: ...
    def add(self, repo: str, commit: str, chunks: list[Chunk], vectors: list[list[float]]) -> None: ...
    def by_name(self, repo: str, commit: str, short_name: str) -> list[Chunk]: ...
    def callers(self, repo: str, commit: str, short_name: str) -> list[Chunk]: ...
    def nearest(self, repo: str, commit: str, vector: list[float], k: int) -> list[tuple[Chunk, float]]: ...


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


class MemoryStore:
    def __init__(self):
        self._data: dict[tuple[str, str], list[tuple[Chunk, list[float]]]] = {}

    def has_index(self, repo, commit):
        return (repo, commit) in self._data

    def add(self, repo, commit, chunks, vectors):
        self._data.setdefault((repo, commit), []).extend(zip(chunks, vectors))

    def by_name(self, repo, commit, short_name):
        return [c for c, _ in self._data.get((repo, commit), []) if c.short_name == short_name]

    def callers(self, repo, commit, short_name):
        return [c for c, _ in self._data.get((repo, commit), []) if short_name in c.calls]

    def nearest(self, repo, commit, vector, k):
        scored = [(c, _cosine(vector, v)) for c, v in self._data.get((repo, commit), [])]
        return sorted(scored, key=lambda x: -x[1])[:k]


_SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS rag_chunks (
    id          bigserial PRIMARY KEY,
    repo        text NOT NULL,
    commit_sha  text NOT NULL,
    file        text NOT NULL,
    name        text NOT NULL,
    short_name  text NOT NULL,
    kind        text NOT NULL,
    start_line  int  NOT NULL,
    end_line    int  NOT NULL,
    code        text NOT NULL,
    calls       text[] NOT NULL,
    embedding   vector({EMBED_DIM}) NOT NULL
);
CREATE INDEX IF NOT EXISTS rag_chunks_name  ON rag_chunks (repo, commit_sha, short_name);
CREATE INDEX IF NOT EXISTS rag_chunks_calls ON rag_chunks USING gin (calls);
CREATE INDEX IF NOT EXISTS rag_chunks_vec   ON rag_chunks USING hnsw (embedding vector_cosine_ops);
-- İndeksleme bitince buraya bir satır yazılır; yarıda kalan indeks "var" sayılmaz
CREATE TABLE IF NOT EXISTS rag_indexes (
    repo        text NOT NULL,
    commit_sha  text NOT NULL,
    chunk_count int  NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (repo, commit_sha)
);
"""

_COLS = "file, name, kind, start_line, end_line, code, calls"


def _vec(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def _row_to_chunk(row) -> Chunk:
    file, name, kind, start, end, code, calls = row[:7]
    return Chunk(file=file, name=name, kind=kind, start_line=start, end_line=end, code=code, calls=list(calls))


class PgStore:
    def __init__(self, host: str, port: int, user: str, password: str, dbname: str):
        import psycopg

        self._conn = psycopg.connect(host=host, port=port, user=user, password=password, dbname=dbname, autocommit=True)
        self._conn.execute(_SCHEMA)
        # Filtreli vektör aramasında (repo + commit) HNSW yeterli sonuç döndürene kadar taramaya devam etsin
        self._conn.execute("SET hnsw.iterative_scan = relaxed_order")

    def close(self):
        self._conn.close()

    def has_index(self, repo, commit):
        q = "SELECT 1 FROM rag_indexes WHERE repo = %s AND commit_sha = %s"
        return self._conn.execute(q, (repo, commit)).fetchone() is not None

    def add(self, repo, commit, chunks, vectors):
        with self._conn.transaction():
            self._conn.execute("DELETE FROM rag_chunks WHERE repo = %s AND commit_sha = %s", (repo, commit))
            with self._conn.cursor() as cur:
                cur.executemany(
                    f"INSERT INTO rag_chunks (repo, commit_sha, short_name, embedding, {_COLS}) "
                    "VALUES (%s, %s, %s, %s::vector, %s, %s, %s, %s, %s, %s, %s)",
                    [
                        (repo, commit, c.short_name, _vec(v), c.file, c.name, c.kind, c.start_line, c.end_line,
                         c.code, c.calls)
                        for c, v in zip(chunks, vectors)
                    ],
                )
            self._conn.execute(
                "INSERT INTO rag_indexes (repo, commit_sha, chunk_count) VALUES (%s, %s, %s) "
                "ON CONFLICT (repo, commit_sha) DO UPDATE SET chunk_count = EXCLUDED.chunk_count, created_at = now()",
                (repo, commit, len(chunks)),
            )

    def by_name(self, repo, commit, short_name):
        q = f"SELECT {_COLS} FROM rag_chunks WHERE repo = %s AND commit_sha = %s AND short_name = %s"
        return [_row_to_chunk(r) for r in self._conn.execute(q, (repo, commit, short_name))]

    def callers(self, repo, commit, short_name):
        q = f"SELECT {_COLS} FROM rag_chunks WHERE repo = %s AND commit_sha = %s AND calls @> ARRAY[%s]::text[]"
        return [_row_to_chunk(r) for r in self._conn.execute(q, (repo, commit, short_name))]

    def nearest(self, repo, commit, vector, k):
        q = (
            f"SELECT {_COLS}, 1 - (embedding <=> %s::vector) AS score FROM rag_chunks "
            "WHERE repo = %s AND commit_sha = %s ORDER BY embedding <=> %s::vector LIMIT %s"
        )
        v = _vec(vector)
        return [(_row_to_chunk(r), float(r[7])) for r in self._conn.execute(q, (v, repo, commit, v, k))]
