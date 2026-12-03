from datetime import date, timedelta

from hotel.availability import is_free
from hotel.bookings import find_booking, insert_booking
from hotel.locks import room_lock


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
