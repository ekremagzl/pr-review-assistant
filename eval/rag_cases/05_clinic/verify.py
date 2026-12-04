"""05_clinic: her işaretli hatanın gerçekten hata olduğunu kodu çalıştırarak gösterir."""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _verify import Request, check, done, workspace  # noqa: E402

workspace(Path(__file__).resolve().parent, {"CLINIC_DB": ":memory:", "CLINIC_WEBHOOK_SECRET": "s3cr3t"})
from clinic import db  # noqa: E402
from clinic.audit import recent_events  # noqa: E402
from clinic.routes import appointments, webhooks  # noqa: E402

db.create_tables()
db.execute("INSERT INTO patients VALUES (1, 'Zeynep', '12345678901', '+905551')")
A = appointments.AppointmentRoutes()
user = {"patient_id": 1}
day = datetime.now().date() + timedelta(days=7)
monday = datetime.combine(day - timedelta(days=day.weekday()) + timedelta(days=7), datetime.min.time())
valid = (monday + timedelta(hours=10)).isoformat()
sunday = (monday - timedelta(days=1) + timedelta(hours=10)).isoformat()
base = {"service": "muayene", "doctor_id": 3, "minutes": 30}

# appointments.py:27 0 < m > 120 negatif süreyi kabul ediyor
r = A.book(Request(user=user, json={**base, "starts_at": sunday, "minutes": -15}))
check("appointments.py:27 negatif süre süre kontrolünden geçiyor", r != ({"error": "süre 1-120 dakika olmalı"}, 400), str(r))

# appointments.py:31 Decimal * float
try:
    A.book(Request(user=user, json={**base, "starts_at": sunday, "pay_online": True}))
    check("appointments.py:31 Decimal * float", False)
except TypeError as e:
    check("appointments.py:31 Decimal * float", True, f"TypeError: {e}")

# appointments.py:35 geçerli saat reddediliyor, pazar kabul ediliyor
r_valid = A.book(Request(user=user, json={**base, "starts_at": valid}))
r_sunday = A.book(Request(user=user, json={**base, "starts_at": sunday}))
check("appointments.py:35 doğrulayıcının hata listesi ters yorumlanıyor",
      r_valid == ({"error": "bu saate randevu verilemez"}, 400) and "id" in r_sunday, f"geçerli: {r_valid}, pazar: {r_sunday}")

# appointments.py:42 denetim akışında TC no ve şikâyet
A.book(Request(user=user, json={**base, "starts_at": sunday, "complaint": "göğüs ağrısı"}))
feed = json.loads(recent_events()[0]["data"])
check("appointments.py:42 TC no ve şikâyet herkesin gördüğü akışta", feed.get("tc_no") == "12345678901" and feed.get("complaint"), str(feed))

# appointments.py:50 compare_slots -1 de doğru sayılıyor: öne alma hiç yapılamıyor
appt_id = r_sunday["id"]
db.execute("UPDATE appointments SET starts_at = ? WHERE id = ?", ((monday + timedelta(days=2, hours=10)).isoformat(), appt_id))
r = A.move_earlier(Request(user=user, json={"starts_at": valid}), appt_id)
check("appointments.py:50 daha erken saate alma reddediliyor", r == ({"error": "randevu yalnızca öne alınabilir"}, 409), str(r))

# appointments.py:60 ayarlarda 48 saat, kodda 24
db.execute("UPDATE appointments SET starts_at = ? WHERE id = ?", ((datetime.now() + timedelta(hours=30)).isoformat(), appt_id))
r = A.cancel(Request(user=user), appt_id)
from clinic import settings  # noqa: E402
check("appointments.py:60 48 saatlik sınır içinde iptal kabul ediliyor", r == {"ok": True} and settings.CANCEL_WINDOW_HOURS == 48, "30 saat kala")

# webhooks.py:9 gizli değer != ile karşılaştırılıyor (sabit süreli değil)
import inspect  # noqa: E402
src = inspect.getsource(webhooks.WebhookRoutes.lab_result)
check("webhooks.py:9 gizli değer hmac.compare_digest yerine != ile", "!= settings.WEBHOOK_SECRET" in src and "compare_digest" not in src)
done()
