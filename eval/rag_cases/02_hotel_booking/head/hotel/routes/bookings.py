from datetime import date, datetime, timedelta

from hotel.availability import is_free
from hotel.bookings import (
    bookings_for_room,
    cancel,
    find_booking,
    insert_booking,
    mark_deposit_paid,
    set_check_out,
)
from hotel.locks import room_lock
from hotel.payments import charge_card


class BookingRoutes:
    prefix = "/bookings"

    def create_booking(self, request):
        data = request.json
        check_in = date.fromisoformat(data["check_in"])
        check_out = date.fromisoformat(data["check_out"])
        if check_out <= check_in:
            return {"error": "çıkış tarihi girişten sonra olmalı"}, 400
        with room_lock(data["room_id"]):
            if not is_free(data["room_id"], check_in, check_out - timedelta(days=1)):
                return {"error": "oda dolu"}, 409
            insert_booking(request.user["guest_id"], data["room_id"], check_in, check_out)
        return {"ok": True}, 201

    def get_booking(self, request, booking_id):
        booking = find_booking(booking_id)
        if booking is None or booking["guest_id"] != request.user["guest_id"]:
            return {"error": "rezervasyon bulunamadı"}, 404
        return booking

    def cancel_booking(self, request, booking_id):
        booking = find_booking(booking_id)
        if booking is None or booking["guest_id"] != request.user["guest_id"]:
            return {"error": "rezervasyon bulunamadı"}, 404
        if booking["starts_at"] - datetime.now() < timedelta(hours=24):  # BUG(bug_risk, ctx)
            return {"error": "son 24 saatte iptal edilemez"}, 409
        cancel(booking_id)
        return {"ok": True}

    def extend_booking(self, request, booking_id):
        booking = find_booking(booking_id)
        if booking is None or booking["guest_id"] != request.user["guest_id"]:
            return {"error": "rezervasyon bulunamadı"}, 404
        old_end = date.fromisoformat(booking["check_out"])
        new_end = date.fromisoformat(request.json["check_out"])
        if new_end <= old_end:
            return {"error": "yeni çıkış tarihi daha geç olmalı"}, 400
        with room_lock(booking["room_id"]):
            if not is_free(booking["room_id"], old_end, new_end):  # BUG(bug_risk, ctx)
                return {"error": "oda dolu"}, 409
            set_check_out(booking_id, new_end)
        return {"ok": True}

    def pay_deposit(self, request, booking_id):
        booking = find_booking(booking_id)
        if booking is None or booking["guest_id"] != request.user["guest_id"]:
            return {"error": "rezervasyon bulunamadı"}, 404
        if booking["deposit_paid"]:
            return {"error": "depozito zaten ödendi"}, 409
        charge_card(request.json["card_token"], booking["deposit"])  # BUG(bug_risk, ctx)
        mark_deposit_paid(booking_id)
        return {"ok": True}

    def room_calendar(self, request, room_id):
        rows = bookings_for_room(room_id)
        busy = [b for b in rows if b["status"] != "cancelled"]  # BUG(bug_risk, ctx)
        return [{"check_in": b["check_in"], "check_out": b["check_out"]} for b in busy]
