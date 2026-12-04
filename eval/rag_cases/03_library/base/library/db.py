import os
import sqlite3

_conn = sqlite3.connect(os.environ.get("LIBRARY_DB", "library.db"), check_same_thread=False)
_conn.row_factory = sqlite3.Row

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, title TEXT, author TEXT, isbn TEXT);
CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY, name TEXT, email TEXT);
CREATE TABLE IF NOT EXISTS permissions (member_id INTEGER, name TEXT);
CREATE TABLE IF NOT EXISTS loans (id INTEGER PRIMARY KEY, book_id INTEGER, member_id INTEGER,
    due TEXT, returned TEXT, fine REAL DEFAULT 0);
"""


def create_tables():
    _conn.executescript(SCHEMA)


def query(sql, params=()):
    """Parametreli SELECT; satırları dict listesi olarak döndürür."""
    return [dict(r) for r in _conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    with _conn:
        return _conn.execute(sql, params).rowcount
