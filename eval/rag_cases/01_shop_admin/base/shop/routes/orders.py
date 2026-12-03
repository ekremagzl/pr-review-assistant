from shop import db
from shop.security import Forbidden


class OrderRoutes:
    prefix = "/orders"

    def get_order(self, request, order_id):
        order = db.find("orders", order_id)
        if order is None:
            return {"error": "sipariş bulunamadı"}, 404
        if order["user_id"] != request.user["id"]:
            raise Forbidden("bu sipariş size ait değil")
        return order

    def my_orders(self, request):
        return db.query("SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC", (request.user["id"],))
