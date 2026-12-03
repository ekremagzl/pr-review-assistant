from hotel import db
from hotel.guests import public_profile


class GuestRoutes:
    prefix = "/guests"

    def me(self, request):
        return public_profile(request.user["guest_id"])

    def rename(self, request):
        db.execute("UPDATE guests SET name = ? WHERE id = ?", (request.json["name"], request.user["guest_id"]))
        return {"ok": True}
