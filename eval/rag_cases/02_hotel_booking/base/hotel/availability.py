from hotel import db


def is_free(room_id, first_night, last_night):
    """Oda bu geceler boş mu? İki uç da DAHİLDİR: last_night konaklanan son gecedir, çıkış günü değildir."""
    rows = db.query(
        "SELECT 1 FROM bookings WHERE room_id = ? AND status = 'active' AND check_in <= ? AND check_out > ?",
        (room_id, last_night.isoformat(), first_night.isoformat()),
    )
    return not rows
