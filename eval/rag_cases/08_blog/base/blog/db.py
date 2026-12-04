import os
import sqlite3

_conn = sqlite3.connect(os.environ.get("BLOG_DB", "blog.db"), check_same_thread=False)
_conn.row_factory = sqlite3.Row

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (id INTEGER PRIMARY KEY, author_id INTEGER, title TEXT, slug TEXT UNIQUE, body TEXT,
    status TEXT DEFAULT 'draft');
CREATE TABLE IF NOT EXISTS tags (post_id INTEGER, name TEXT);
"""


def create_tables():
    _conn.executescript(SCHEMA)


def query(sql, params=()):
    """Parametreli SELECT; satırları dict listesi olarak döndürür."""
    return [dict(r) for r in _conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    with _conn:
        cur = _conn.execute(sql, params)
        return cur.lastrowid if sql.lstrip().upper().startswith("INSERT") else cur.rowcount
