import pickle

from tickets import db, roles
from tickets.seats import seats_for
from tickets.web import api_endpoint, form_endpoint

VIP_PRICE, STANDARD_PRICE = 1500, 600


class OrderRoutes:
    prefix = "/orders"

    def mine(self, request):
        return db.query("SELECT * FROM orders WHERE user_id = ? ORDER BY id", (request.session["user_id"],))

    def _price(self, kind):
        if kind == "vip":
            return VIP_PRICE
        if kind == "student":
            discounted = STANDARD_PRICE // 2  # BUG(bug_risk)
        return STANDARD_PRICE

    @form_endpoint
    def buy(self, request):
        kind = request.json.get("kind", "standard")
        db.execute("INSERT INTO orders (user_id, event_id, kind, price) VALUES (?, ?, ?, ?)",
                   (request.session["user_id"], request.json["event_id"], kind, self._price(kind)))
        return {"ok": True}

    def ticket(self, request, order_id):
        rows = db.query("SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, request.session["user_id"]))
        if not rows:
            return {"error": "sipariş bulunamadı"}, 404
        return {"order": rows[0], "gate_seat": seats_for(order_id)[0]}  # BUG(bug_risk, ctx)

    @api_endpoint  # BUG(security, ctx)
    def transfer(self, request, order_id):
        new_owner = db.query("SELECT id FROM users WHERE email = ?", (request.json["email"],))
        if not new_owner:
            return {"error": "kullanıcı bulunamadı"}, 404
        db.execute("UPDATE orders SET user_id = ? WHERE id = ? AND user_id = ?",
                   (new_owner[0]["id"], order_id, request.session["user_id"]))
        return {"ok": True}

    @form_endpoint
    def refund(self, request, order_id):
        if roles.level(request.session["role"]) >= roles.level("staff"):  # BUG(security, ctx)
            db.execute("UPDATE orders SET status = 'refunded' WHERE id = ?", (order_id,))
            return {"ok": True}
        return {"error": "yetki yok"}, 403

    def import_orders(self, request):
        if not roles.at_least(request.session["role"], "admin"):
            return {"error": "yetki yok"}, 403
        rows = pickle.loads(request.body)  # BUG(security)
        for row in rows:
            db.execute("INSERT INTO orders (user_id, event_id, kind, price) VALUES (?, ?, ?, ?)",
                       (row["user_id"], row["event_id"], row["kind"], row["price"]))
        return {"imported": len(rows)}
