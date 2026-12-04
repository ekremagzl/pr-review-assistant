from datetime import datetime, timedelta

from cargo import config
from cargo.access import scoped_filters
from cargo.shipments import find_shipments
from cargo.sms import send_sms


class AlertRoutes:
    prefix = "/alerts"

    def delayed(self, request):
        """Tahmini teslim süresi DELAY_HOURS'tan fazla geçmiş gönderiler; SMS açıksa alıcılara haber verilir."""
        limit = datetime.now() - timedelta(hours=config.get_int("DELAY_HOURS"))
        shipments = find_shipments({**scoped_filters(request.user), "status": "in_transit"})
        late = [s for s in shipments if datetime.fromisoformat(s["eta"]) < limit]
        if config.get("SMS_ENABLED"):  # BUG(bug_risk, ctx)
            for s in late:
                send_sms(s["receiver_phone"], f"{s['id']} numaralı gönderiniz gecikmeli, özür dileriz.")  # BUG(performance, ctx)
        return {"late": [s["id"] for s in late]}
