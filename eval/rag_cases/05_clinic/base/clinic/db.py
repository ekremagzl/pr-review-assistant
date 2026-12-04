import os
import sqlite3

_conn = sqlite3.connect(os.environ.get("CLINIC_DB", "clinic.db"), check_same_thread=False)
_conn.row_factory = sqlite3.Row

SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (id INTEGER PRIMARY KEY, name TEXT, tc_no TEXT, phone TEXT);
CREATE TABLE IF NOT EXISTS appointments (id INTEGER PRIMARY KEY, patient_id INTEGER, doctor_id INTEGER, service TEXT,
    starts_at TEXT, minutes INTEGER, total TEXT, status TEXT DEFAULT 'booked');
CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, action TEXT, data TEXT);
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
