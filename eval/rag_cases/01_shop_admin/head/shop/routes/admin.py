from shop import db
from shop.mail import send_email
from shop.security import hash_password, require_admin
from shop.users import get_user, set_password_hash


class AdminRoutes:
    prefix = "/admin"

    @require_admin
    def list_users(self, request):
        return db.query("SELECT id, email, is_admin FROM users ORDER BY id")

    @require_admin
    def ban_user(self, request, user_id):
        user = get_user(user_id)
        if user is None:
            return {"error": "kullanıcı bulunamadı"}, 404
        db.execute("UPDATE users SET banned = 1 WHERE id = ?", (user_id,))
        return {"ok": True}

    def reset_password(self, request, user_id):  # BUG(security, ctx)
        user = get_user(user_id)
        new_password = request.json["password"]
        set_password_hash(user_id, hash_password(new_password))  # BUG(security, ctx)
        email = user["email"]  # BUG(bug_risk, ctx)
        send_email("Şifreniz sıfırlandı", email)  # BUG(bug_risk, ctx)
        return {"ok": True}

    @require_admin
    def order_stats(self, request):
        orders = db.query("SELECT total FROM orders")
        total = sum(o["total"] for o in orders)
        return {"count": len(orders), "average": total / len(orders)}  # BUG(bug_risk)
