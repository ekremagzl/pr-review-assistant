from datetime import datetime

from hotel import db


def find_booking(booking_id):
    """Rezervasyonu döndürür, yoksa None. starts_at saat dilimi bilgili (UTC) datetime'dır."""
    rows = db.query("SELECT * FROM bookings WHERE id = ?", (booking_id,))
    if not rows:
        return None
    booking = rows[0]
    booking["starts_at"] = datetime.fromisoformat(booking["starts_at"])  # ör. 2026-05-01T12:00:00+00:00
    return booking


def bookings_for_room(room_id):
    """Odanın bütün rezervasyonları. status değeri "active" veya "canceled" olur."""
    return db.query("SELECT * FROM bookings WHERE room_id = ? ORDER BY check_in", (room_id,))


def insert_booking(guest_id, room_id, check_in, check_out):
    db.execute(
        "INSERT INTO bookings (guest_id, room_id, check_in, check_out, starts_at, status) "
        "VALUES (?, ?, ?, ?, ?, 'active')",
        (guest_id, room_id, check_in.isoformat(), check_out.isoformat(), f"{check_in.isoformat()}T12:00:00+00:00"),
    )


def cancel(booking_id):
    db.execute("UPDATE bookings SET status = 'canceled' WHERE id = ?", (booking_id,))


def set_check_out(booking_id, check_out):
    db.execute("UPDATE bookings SET check_out = ? WHERE id = ?", (check_out.isoformat(), booking_id))


def mark_deposit_paid(booking_id):
    db.execute("UPDATE bookings SET deposit_paid = 1 WHERE id = ?", (booking_id,))
