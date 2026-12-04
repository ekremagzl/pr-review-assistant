from datetime import date

from library import db

DAILY_FINE = 2.5


def find_loan(loan_id):
    rows = db.query("SELECT * FROM loans WHERE id = ?", (loan_id,))
    return rows[0] if rows else None


def overdue_loans(today=None):
    """Süresi geçmiş ve iade edilmemiş ödünçleri TEK TEK üretir (generator).

    Sonuç bir kez dolaşılabilir; ikinci kez dolaşmak gerekiyorsa list(...) ile listeye çevirin.
    """
    today = today or date.today()
    for row in db.query("SELECT * FROM loans WHERE returned IS NULL ORDER BY due"):
        if date.fromisoformat(row["due"]) < today:
            yield row


def apply_fines(loan, today=None):
    """Gecikme cezasını hesaplayıp loan sözlüğüne YERİNDE yazar (loan["fine"]). Bir şey döndürmez."""
    today = today or date.today()
    late_days = (today - date.fromisoformat(loan["due"])).days
    loan["fine"] = round(max(late_days, 0) * DAILY_FINE, 2)


def mark_returned(loan_id, fine, today=None):
    today = today or date.today()
    db.execute("UPDATE loans SET returned = ?, fine = ? WHERE id = ?", (today.isoformat(), fine, loan_id))


def count_loans(member_id):
    return db.query("SELECT COUNT(*) AS n FROM loans WHERE member_id = ? AND returned IS NULL", (member_id,))[0]["n"]
