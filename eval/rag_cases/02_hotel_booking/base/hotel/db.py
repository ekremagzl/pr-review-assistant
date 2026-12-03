import sqlite3

_conn = sqlite3.connect("hotel.db", check_same_thread=False)
_conn.row_factory = sqlite3.Row


def query(sql, params=()):
    """Parametreli SELECT; satırları dict listesi olarak döndürür."""
    return [dict(r) for r in _conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    with _conn:
        return _conn.execute(sql, params).rowcount
