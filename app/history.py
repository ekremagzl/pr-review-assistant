"""İnceleme geçmişi: botun yaptığı her inceleme PostgreSQL'e yazılır, web paneli buradan okur.

rag/store.py ile aynı düzen: PgHistory kalıcı, MemoryHistory testler için. Kayıt bir ek özelliktir;
veritabanı kapalıysa inceleme yine yapılır, sadece geçmişe yazılmaz (save_review hata fırlatmaz).
"""

import asyncio
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Protocol

from app import config

logger = logging.getLogger("pr-review")


@dataclass
class ReviewRecord:
    repo: str
    pr_number: int
    title: str
    head_sha: str
    # done: yorum yazıldı | too_large: 500 satır sınırı | llm_error: model cevap vermedi | error: diğer hatalar
    status: str = "error"
    model: str = ""
    rag_parts: int | None = None  # None: RAG kullanılmadı
    rejected_count: int = 0       # doğrulama katmanının elediği bulgu
    duration_s: float = 0.0
    summary: str = ""
    comment_url: str = ""
    findings: list[dict] = field(default_factory=list)
    id: int | None = None
    created_at: datetime | None = None


# Paneldeki sekmeler. high: en az bir yüksek önemli bulgu, clean: tamamlandı ve bulgu yok, failed: tamamlanmadı
VIEWS = ("all", "high", "clean", "failed")


def matches(r: ReviewRecord, view: str) -> bool:
    if view == "high":
        return r.status == "done" and any(f.get("severity") == "high" for f in r.findings)
    if view == "clean":
        return r.status == "done" and not r.findings
    if view == "failed":
        return r.status != "done"
    return True


class History(Protocol):
    def save(self, record: ReviewRecord) -> int: ...
    def recent(self, repo: str | None, limit: int, offset: int, view: str = "all") -> tuple[list[ReviewRecord], int]: ...
    def counts(self, repo: str | None) -> dict[str, int]: ...  # her sekmedeki inceleme sayısı
    def get(self, review_id: int) -> ReviewRecord | None: ...
    def repos(self) -> list[str]: ...
    def close(self) -> None: ...


class MemoryHistory:
    def __init__(self):
        self._rows: list[ReviewRecord] = []

    def save(self, record):
        record.id, record.created_at = len(self._rows) + 1, record.created_at or datetime.now(timezone.utc)
        self._rows.append(record)
        return record.id

    def _of(self, repo):
        return [r for r in reversed(self._rows) if repo is None or r.repo == repo]

    def recent(self, repo, limit, offset, view="all"):
        rows = [r for r in self._of(repo) if matches(r, view)]
        return rows[offset:offset + limit], len(rows)

    def counts(self, repo):
        rows = self._of(repo)
        return {v: sum(matches(r, v) for r in rows) for v in VIEWS}

    def get(self, review_id):
        return next((r for r in self._rows if r.id == review_id), None)

    def repos(self):
        return sorted({r.repo for r in self._rows})

    def close(self):
        pass


_SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
    id             bigserial PRIMARY KEY,
    created_at     timestamptz NOT NULL DEFAULT now(),
    repo           text NOT NULL,
    pr_number      int  NOT NULL,
    title          text NOT NULL,
    head_sha       text NOT NULL,
    status         text NOT NULL,
    model          text NOT NULL,
    rag_parts      int,
    rejected_count int  NOT NULL,
    duration_s     real NOT NULL,
    summary        text NOT NULL,
    comment_url    text NOT NULL,
    findings       jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS reviews_repo ON reviews (repo, id DESC);
"""

# matches() ile aynı kurallar, SQL olarak (findings @> ...: listede severity'si high olan bir bulgu var)
_VIEW_SQL = {
    "all": "TRUE",
    "high": "status = 'done' AND findings @> '[{\"severity\": \"high\"}]'",
    "clean": "status = 'done' AND jsonb_array_length(findings) = 0",
    "failed": "status <> 'done'",
}

_INSERT_COLS = ["repo", "pr_number", "title", "head_sha", "status", "model", "rag_parts", "rejected_count",
                "duration_s", "summary", "comment_url", "findings"]
_COLS = ", ".join([*_INSERT_COLS, "id", "created_at"])


class PgHistory:
    def __init__(self, host: str, port: int, user: str, password: str, dbname: str):
        import psycopg
        from psycopg.rows import dict_row

        # connect_timeout: veritabanı kapalıyken inceleme uzun süre beklemesin
        self._conn = psycopg.connect(host=host, port=port, user=user, password=password, dbname=dbname,
                                     autocommit=True, connect_timeout=5, row_factory=dict_row)
        self._conn.execute(_SCHEMA)

    def close(self):
        self._conn.close()

    def save(self, record):
        from psycopg.types.json import Jsonb

        values = asdict(record)
        values["findings"] = Jsonb(values["findings"])
        marks = ", ".join(["%s"] * len(_INSERT_COLS))
        row = self._conn.execute(
            f"INSERT INTO reviews ({', '.join(_INSERT_COLS)}) VALUES ({marks}) RETURNING id",
            [values[c] for c in _INSERT_COLS],
        ).fetchone()
        return row["id"]

    def recent(self, repo, limit, offset, view="all"):
        where, params = ("WHERE repo = %s AND ", [repo]) if repo is not None else ("WHERE ", [])
        where += _VIEW_SQL[view]
        rows = self._conn.execute(
            f"SELECT {_COLS} FROM reviews {where} ORDER BY id DESC LIMIT %s OFFSET %s", [*params, limit, offset]
        ).fetchall()
        total = self._conn.execute(f"SELECT count(*) AS n FROM reviews {where}", params).fetchone()["n"]
        return [ReviewRecord(**r) for r in rows], total

    def counts(self, repo):
        where, params = ("WHERE repo = %s", [repo]) if repo is not None else ("", [])
        cols = ", ".join(f"count(*) FILTER (WHERE {sql}) AS \"{view}\"" for view, sql in _VIEW_SQL.items())
        return dict(self._conn.execute(f"SELECT {cols} FROM reviews {where}", params).fetchone())

    def get(self, review_id):
        row = self._conn.execute(f"SELECT {_COLS} FROM reviews WHERE id = %s", [review_id]).fetchone()
        return ReviewRecord(**row) if row else None

    def repos(self):
        return [r["repo"] for r in self._conn.execute("SELECT DISTINCT repo FROM reviews ORDER BY repo")]


def new_history() -> History:
    return PgHistory(config.POSTGRES_HOST, config.POSTGRES_PORT, config.POSTGRES_USER,
                     config.POSTGRES_PASSWORD, config.POSTGRES_DB)


def _save(record: ReviewRecord) -> int:
    history = new_history()
    try:
        return history.save(record)
    finally:
        history.close()


async def save_review(record: ReviewRecord) -> None:
    if not config.POSTGRES_USER:
        return  # veritabanı ayarlanmamış: geçmiş tutulmuyor
    try:
        review_id = await asyncio.to_thread(_save, record)
        logger.info("İnceleme geçmişe yazıldı: #%s (%s)", review_id, record.status)
    except Exception as e:
        logger.warning("İnceleme geçmişe yazılamadı: %s", str(e)[:200])
