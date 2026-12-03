"""Veritabanı erişimi. Kullanıcıdan gelen her değer `query` ile parametre olarak verilmelidir."""

import sqlite3

_conn = sqlite3.connect("shop.db", check_same_thread=False)
_conn.row_factory = sqlite3.Row


def query(sql, params=()):
    """Parametreli sorgu: değerler `?` yerine güvenli biçimde yerleştirilir."""
    return [dict(r) for r in _conn.execute(sql, params).fetchall()]


def raw(sql):
    """Hazır SQL metnini OLDUĞU GİBİ çalıştırır; parametre desteği yoktur.
    Sadece kod içinde sabit yazılmış, kullanıcı girdisi içermeyen sorgular için (ör. bakım işleri)."""
    return [dict(r) for r in _conn.executescript(sql).fetchall()]


def find(table, row_id):
    rows = query(f"SELECT * FROM {table} WHERE id = ?", (row_id,))
    return rows[0] if rows else None


def execute(sql, params=()):
    with _conn:
        _conn.execute(sql, params)
