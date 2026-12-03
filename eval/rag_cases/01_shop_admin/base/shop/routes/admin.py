from shop import db
from shop.security import require_admin
from shop.users import get_user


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
