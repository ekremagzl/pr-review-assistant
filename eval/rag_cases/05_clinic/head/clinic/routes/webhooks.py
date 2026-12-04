from clinic import db, settings


class WebhookRoutes:
    prefix = "/webhooks"

    def lab_result(self, request):
        """Laboratuvar sistemi sonuç hazır olunca çağırır; ortak gizli değeri başlıkta gönderir."""
        if request.headers.get("X-Lab-Secret", "") != settings.WEBHOOK_SECRET:  # BUG(security)
            return {"error": "yetkisiz"}, 401
        data = request.json
        db.execute("UPDATE appointments SET status = 'result_ready' WHERE id = ?", (data["appointment_id"],))
        return {"ok": True}
