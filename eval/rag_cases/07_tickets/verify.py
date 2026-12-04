"""07_tickets: her işaretli hatanın gerçekten hata olduğunu kodu çalıştırarak gösterir."""
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _verify import Request, check, done, workspace  # noqa: E402

workspace(Path(__file__).resolve().parent, {"TICKETS_DB": ":memory:"})
from tickets import db  # noqa: E402
from tickets.auth import hash_password  # noqa: E402
from tickets.routes import account, orders  # noqa: E402
from tickets.settings_store import load_settings  # noqa: E402

db.create_tables()
db.execute("INSERT INTO users (id, email, role, password_hash) VALUES (1, 'a@example.com', 'viewer', ?), "
           "(2, 'b@example.com', 'admin', ?)", (hash_password("pw1"), hash_password("pw2")))
db.execute("INSERT INTO orders (id, user_id, event_id, kind, price) VALUES (5, 1, 9, 'standard', 600)")
db.execute("INSERT INTO seats VALUES (5, 'B12'), (5, 'B13')")
O, A = orders.OrderRoutes(), account.AccountRoutes()
csrf = {"csrf": "tok"}
hdr = {"X-CSRF-Token": "tok"}

# orders.py:20 öğrenci indirimi döndürülmüyor
O.buy(Request(session={"user_id": 1, **csrf}, headers=hdr, json={"event_id": 9, "kind": "student"}))
price = db.query("SELECT price FROM orders WHERE kind = 'student'")[0]["price"]
check("orders.py:20 öğrenci tam fiyat ödüyor", price == 600, f"{price} TL")

# orders.py:34 set indekslenemez
try:
    O.ticket(Request(session={"user_id": 1}), 5)
    check("orders.py:34 set indeksleniyor", False)
except TypeError as e:
    check("orders.py:34 set indeksleniyor", True, f"TypeError: {e}")

# orders.py:36 CSRF belirteci olmadan (başka siteden) bilet devri
r = O.transfer(Request(session={"user_id": 1}, json={"email": "b@example.com"}), 5)
owner = db.query("SELECT user_id FROM orders WHERE id = 5")[0]["user_id"]
check("orders.py:36 CSRF belirteci olmadan devir yapılıyor", r == {"ok": True} and owner == 2, str(r))

# orders.py:47 viewer iade yapabiliyor, admin yapamıyor
r_viewer = O.refund(Request(session={"user_id": 1, "role": "viewer", **csrf}, headers=hdr), 5)
r_admin = O.refund(Request(session={"user_id": 2, "role": "admin", **csrf}, headers=hdr), 5)
check("orders.py:47 yetki karşılaştırması ters", r_viewer == {"ok": True} and r_admin[1] == 403, f"viewer {r_viewer}, admin {r_admin}")

# orders.py:55 pickle ile kod çalıştırma
ran = []


def mark(msg):
    ran.append(msg)


class Evil:
    def __reduce__(self):
        return (mark, ("saldırganın kodu çalıştı",))


try:
    O.import_orders(Request(session={"role": "admin"}, body=pickle.dumps(Evil())))
except TypeError:
    pass
check("orders.py:55 pickle.loads istek gövdesindeki kodu çalıştırıyor", ran == ["saldırganın kodu çalıştı"], str(ran))

# account.py:18 oturum çerezi güvensiz varsayılanlarla
r = A.login(Request(json={"email": "a@example.com", "password": "pw1"}))
cookie = r.cookies["session"]
check("account.py:18 oturum çerezi secure/httponly değil", not cookie["secure"] and not cookie["httponly"], str(cookie))

# account.py:24 sığ birleştirme kullanıcının diğer e-posta tercihlerini siliyor
A.update_settings(Request(session={"user_id": 1, **csrf}, headers=hdr, json={"email": {"reminders": False, "receipts": True, "newsletter": False}}))
before = load_settings(1)["email"]["reminders"]
A.update_settings(Request(session={"user_id": 1, **csrf}, headers=hdr, json={"email": {"newsletter": True}}))
after = load_settings(1)["email"]["reminders"]
check("account.py:24 bülten açılınca kapatılmış hatırlatmalar yeniden açılıyor", before is False and after is True,
      f"reminders: önce {before}, sonra {after}")
done()
