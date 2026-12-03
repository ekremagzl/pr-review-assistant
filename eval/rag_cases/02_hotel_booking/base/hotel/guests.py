from hotel import db


def full_profile(guest_id):
    """Kimlik ve pasaport numarası dahil bütün alanlar. Yalnızca emniyet bildirimi içindir, API'den döndürülmez."""
    rows = db.query("SELECT id, name, phone, identity_no, passport_no FROM guests WHERE id = ?", (guest_id,))
    return rows[0] if rows else None


def public_profile(guest_id):
    """API cevaplarında kullanılacak alanlar: id ve ad."""
    rows = db.query("SELECT id, name FROM guests WHERE id = ?", (guest_id,))
    return rows[0] if rows else None
