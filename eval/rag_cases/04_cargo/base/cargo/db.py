import os
import sqlite3

_conn = sqlite3.connect(os.environ.get("CARGO_DB", "cargo.db"), check_same_thread=False)
_conn.row_factory = sqlite3.Row

SCHEMA = """
CREATE TABLE IF NOT EXISTS shipments (id INTEGER PRIMARY KEY, company_id INTEGER, courier_id TEXT, status TEXT,
    from_city TEXT, to_city TEXT, receiver_phone TEXT, eta TEXT);
CREATE TABLE IF NOT EXISTS tracking_events (id INTEGER PRIMARY KEY, shipment_id INTEGER, at TEXT, kind TEXT, place TEXT);
CREATE TABLE IF NOT EXISTS notifications (id INTEGER PRIMARY KEY, courier_id TEXT, message TEXT);
"""


def create_tables():
    _conn.executescript(SCHEMA)


def query(sql, params=()):
    """Parametreli SELECT; satırları dict listesi olarak döndürür."""
    return [dict(r) for r in _conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    with _conn:
        return _conn.execute(sql, params).rowcount
