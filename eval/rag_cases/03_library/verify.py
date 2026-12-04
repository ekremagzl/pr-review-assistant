"""03_library: her işaretli hatanın gerçekten hata olduğunu kodu çalıştırarak gösterir."""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _verify import Request, check, done, workspace  # noqa: E402

workspace(Path(__file__).resolve().parent, {"LIBRARY_DB": ":memory:"})
from library import db  # noqa: E402
from library import notify  # noqa: E402
from library.routes import catalog as catalog_routes  # noqa: E402
from library.routes import loans as loan_routes  # noqa: E402

db.create_tables()
old = (date.today() - timedelta(days=10)).isoformat()
db.execute("INSERT INTO members VALUES (1, 'Ayşe', 'ayse@example.com'), (2, 'Can', 'can@example.com')")
db.execute("INSERT INTO permissions VALUES (1, 'borrow'), (1, 'manage_catalog')")  # 2 numaralı üyenin hiç izni yok
for i in range(1, 4):
    db.execute("INSERT INTO loans (id, book_id, member_id, due) VALUES (?, ?, ?, ?)", (i, i, 1 + i % 2, old))
for i in range(1, 46):
    db.execute("INSERT INTO books VALUES (?, ?, 'Yazar', '')", (i, f"Python {i:02d}"))
L, C = loan_routes.LoanRoutes(), catalog_routes.CatalogRoutes()

# loans.py:9 memoize argümana bakmıyor: 1'in izinleri 2'ye de veriliyor
L.can_borrow(Request(user={"member_id": 1}))
r = L.can_borrow(Request(user={"member_id": 2}))
check("loans.py:9 memoize, izni olmayan üye ödünç alabiliyor", r["allowed"] is True, str(r))

# loans.py:37 apply_fines None döndürüyor
try:
    L.return_book(Request(user={"member_id": 2}), 1)
    check("loans.py:37 apply_fines sonucu None", False)
except TypeError as e:
    check("loans.py:37 apply_fines sonucu None", True, f"TypeError: {e}")

# loans.py:46 üreteç ikinci kez dolaşılınca boş (1 numaralı ödünç iade edildi sayılmadı: hata yüzünden yazılamadı)
r = L.overdue_report(Request(user={"member_id": 1}))
check("loans.py:46 üreteç iki kez dolaşılıyor", r["total"] > 0 and r["items"] == [], str(r))

# loans.py:55 son öğe atlanıyor
sent_to = []
loan_routes.send_email = lambda to, subject, body: sent_to.append(to)
r = L.send_reminders(Request(user={"member_id": 1}))
expected = len(list(__import__("library.loans", fromlist=["x"]).overdue_loans()))
check("loans.py:55 range(len-1) son ödünç atlanıyor", r["sent"] == expected - 1, f"{r['sent']} / {expected}")

# catalog.py:19 limit verilmediği için bütün eşleşmeler yükleniyor
seen = []
real_query = db.query
catalog_mod = __import__("library.catalog", fromlist=["x"])
catalog_mod.db.query = lambda sql, params=(): (seen.append(sql), real_query(sql, params))[1]
C.suggest(Request(args={"q": "Python"}))
check("catalog.py:19 öneri için bütün katalog yükleniyor", "LIMIT" not in seen[-1] and len(real_query(seen[-1], ("%Python%",) * 2)) == 45,
      seen[-1])
catalog_mod.db.query = real_query

# catalog.py:26 sayfa 0 boş liste veriyor (sayfa 1'den başlıyor)
r = C.search(Request(args={"q": "Python"}))
check("catalog.py:26 varsayılan sayfa 0 boş", r["total"] == 45 and r["items"] == [], f"total={r['total']}, items={len(r['items'])}")

# catalog.py:30 yerleşik list gölgeleniyor
check("catalog.py:30 'list' yerel değişken", "list" in C.author.__code__.co_varnames)
done()
