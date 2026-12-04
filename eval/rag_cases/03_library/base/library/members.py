from library import db


def get_member(member_id):
    rows = db.query("SELECT id, name, email FROM members WHERE id = ?", (member_id,))
    return rows[0] if rows else None


def permissions_of(member_id):
    """Üyenin izinleri (ör. "borrow", "reserve", "manage_catalog")."""
    return {r["name"] for r in db.query("SELECT name FROM permissions WHERE member_id = ?", (member_id,))}


def emails_of(member_ids):
    """{üye_id: e-posta}, tek sorguyla."""
    ids = list(member_ids)
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    return {r["id"]: r["email"] for r in db.query(f"SELECT id, email FROM members WHERE id IN ({marks})", ids)}
