from shop import db


def get_user(user_id):
    """Kullanıcıyı döndürür. Böyle bir kullanıcı yoksa None döner."""
    return db.find("users", user_id)


def get_user_by_email(email):
    rows = db.query("SELECT * FROM users WHERE email = ?", (email,))
    return rows[0] if rows else None


def set_password_hash(user_id, password_hash):
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))
