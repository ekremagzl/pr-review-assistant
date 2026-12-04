from tickets import db


class OrderRoutes:
    prefix = "/orders"

    def mine(self, request):
        return db.query("SELECT * FROM orders WHERE user_id = ? ORDER BY id", (request.session["user_id"],))
