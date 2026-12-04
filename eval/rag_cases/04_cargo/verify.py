"""04_cargo: her işaretli hatanın gerçekten hata olduğunu kodu çalıştırarak gösterir."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _verify import Request, check, done, workspace  # noqa: E402

workspace(Path(__file__).resolve().parent, {"CARGO_DB": ":memory:", "SMS_ENABLED": "false"})
import requests  # noqa: E402

from cargo import db, sms  # noqa: E402
from cargo.routes import alerts, shipments  # noqa: E402

calls = []


class FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"label_url": "https://x/label.pdf"}


requests.post = lambda url, **kw: (calls.append((url, kw)), FakeResponse())[1]
sleeps = []
sms.time.sleep = lambda s: sleeps.append(s)

db.create_tables()
late = (datetime.now() - timedelta(days=5)).isoformat(timespec="seconds")
db.execute("INSERT INTO shipments VALUES (1, 10, 'K17', 'in_transit', 'Konya', 'İzmir', '+905551', ?)", (late,))
db.execute("INSERT INTO shipments VALUES (2, 20, 'K22', 'in_transit', 'Ankara', 'Bursa', '+905552', ?)", (late,))
db.execute("INSERT INTO shipments VALUES (3, 10, 'K17', 'in_transit', 'Konya', 'Van', '+905553', ?)", (late,))
for at, kind in [("2026-12-01T09:00", "picked_up"), ("2026-12-02T10:00", "hub"), ("2026-12-03T11:00", "out_for_delivery")]:
    db.execute("INSERT INTO tracking_events (shipment_id, at, kind, place) VALUES (1, ?, ?, 'x')", (at, kind))
S, A = shipments.ShipmentRoutes(), alerts.AlertRoutes()
user = {"company_id": 10}

# shipments.py:21 istekteki company_id şirket süzgecini eziyor
r = S.search(Request(user=user, args={"company_id": 20}))
check("shipments.py:21 başka şirketin gönderileri görünüyor", [s["company_id"] for s in r] == [20], str([s["id"] for s in r]))

# shipments.py:31 en yeni olay [0]'da
r = S.timeline(Request(user=user), 1)
check("shipments.py:31 shipped_at son olayın zamanı", r["shipped_at"] == "2026-12-03T11:00", r["shipped_at"])

# shipments.py:41 tek kimlik harf harf dolaşılıyor
S.reassign(Request(user=user, json={"courier_id": "K22"}), 1)
got = [r["courier_id"] for r in db.query("SELECT courier_id FROM notifications")]
check("shipments.py:41 bildirim 'K','2','2' kimliklerine gidiyor", got == ["K", "2", "2"], str(got))

# shipments.py:51 varış şehri yanlış değişkenden
S.book_return(Request(user=user), 1)
payload = calls[-1][1]["json"]
check("shipments.py:51 iade varış şehri gönderinin çıkış şehri değil", payload["to_city"] == "İzmir" == payload["from_city"], str(payload))

# shipments.py:53 TLS doğrulaması kapalı
check("shipments.py:53 verify=False", calls[-1][1].get("verify") is False)

# alerts.py:17 SMS_ENABLED="false" doğru sayılıyor
calls.clear()
r = A.delayed(Request(user=user))
check("alerts.py:17 SMS kapalıyken SMS gidiyor", len(calls) == 2, f"SMS_ENABLED=false, giden SMS {len(calls)}")

# alerts.py:19 her SMS'ten sonra 1 sn bekleniyor
check("alerts.py:19 gönderi başına 1 sn bekleme", sleeps == [1, 1], f"{sum(sleeps)} sn, 2 gönderi için")
done()
