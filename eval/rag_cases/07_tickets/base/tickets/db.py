import os
import sqlite3

_conn = sqlite3.connect(os.environ.get("TICKETS_DB", "tickets.db"), check_same_thread=False)
_conn.row_factory = sqlite3.Row

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, role TEXT, password_hash TEXT, settings TEXT);
CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, user_id INTEGER, event_id INTEGER, kind TEXT, price INTEGER,
    status TEXT DEFAULT 'paid');
CREATE TABLE IF NOT EXISTS seats (order_id INTEGER, code TEXT);
"""


def create_tables():
    _conn.executescript(SCHEMA)


def query(sql, params=()):
    """Parametreli SELECT; satırları dict listesi olarak döndürür."""
    return [dict(r) for r in _conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    with _conn:
        return _conn.execute(sql, params).rowcount
