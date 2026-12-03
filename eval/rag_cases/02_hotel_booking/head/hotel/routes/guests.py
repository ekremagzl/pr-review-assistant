from hotel import db
from hotel.guests import full_profile, public_profile


class GuestRoutes:
    prefix = "/guests"

    def me(self, request):
        return public_profile(request.user["guest_id"])

    def rename(self, request):
        db.execute("UPDATE guests SET name = ? WHERE id = ?", (request.json["name"], request.user["guest_id"]))
        return {"ok": True}

    def companions(self, request, booking_id):
        rows = db.query(
            "SELECT c.guest_id FROM companions c JOIN bookings b ON b.id = c.booking_id "
            "WHERE b.id = ? AND b.guest_id = ?",
            (booking_id, request.user["guest_id"]),
        )
        return [full_profile(r["guest_id"]) for r in rows]  # BUG(security, ctx)

    def update_phone(self, request):
        phone = request.json["phone"].replace(" ", "")
        try:
            db.execute("UPDATE guests SET phone = ? WHERE id = ?", (phone, request.user["guest_id"]))
        except Exception:  # BUG(bug_risk)
            pass
        return {"ok": True}

    def normalize_tags(self, raw, tags=[]):  # BUG(bug_risk)
        for tag in raw.split(","):
            tags.append(tag.strip().lower())
        return tags
