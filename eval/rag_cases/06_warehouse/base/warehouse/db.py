import os
import sqlite3

_conn = sqlite3.connect(os.environ.get("WAREHOUSE_DB", "warehouse.db"), check_same_thread=False)
_conn.row_factory = sqlite3.Row

SCHEMA = """
CREATE TABLE IF NOT EXISTS bins (id TEXT PRIMARY KEY, sku TEXT, qty INTEGER, aisle INTEGER, shelf INTEGER);
CREATE TABLE IF NOT EXISTS reservations (id INTEGER PRIMARY KEY, order_id INTEGER, sku TEXT, qty INTEGER);
"""


def create_tables():
    _conn.executescript(SCHEMA)


def query(sql, params=()):
    """Parametreli SELECT; satırları dict listesi olarak döndürür."""
    return [dict(r) for r in _conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    with _conn:
        return _conn.execute(sql, params).rowcount
