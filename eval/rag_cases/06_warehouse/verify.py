"""06_warehouse: her işaretli hatanın gerçekten hata olduğunu kodu çalıştırarak gösterir."""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _verify import Request, check, done, workspace  # noqa: E402

workspace(Path(__file__).resolve().parent, {"WAREHOUSE_DB": ":memory:"})
import requests  # noqa: E402

from warehouse import db, retry, rules  # noqa: E402
from warehouse.routes import orders  # noqa: E402
from warehouse.stock import OutOfStock, get_bin  # noqa: E402

db.create_tables()
db.execute("INSERT INTO bins VALUES ('A1', 'KTP-0001', 10, 1, 2), ('B4', 'ELK-0002', 1, 4, 1)")
O = orders.OrderRoutes()

# orders.py:20 her öğede yeniden derleme (re önbelleği 512 deseni aşınca gerçekten derler)
compiles = []
real_compile = re.compile
orders.re.compile = lambda p, *a: (compiles.append(p), real_compile(p, *a))[1]
O.check_skus(Request(json={"skus": ["KTP-0001", "x", "ELK-0002"]}))
orders.re.compile = real_compile
check("orders.py:20 re.compile döngüde her öğe için çağrılıyor", len(compiles) == 3, f"{len(compiles)} çağrı")

# orders.py:28 OutOfStock ValueError değil, yakalanmıyor
try:
    O.reserve_item(Request(json={"sku": "ELK-0002", "qty": 5}), 7)
    check("orders.py:28 OutOfStock yakalanmıyor", False)
except OutOfStock as e:
    check("orders.py:28 OutOfStock yakalanmıyor (500)", not isinstance(e, ValueError), repr(e))

# orders.py:36 kopya değiştiriliyor
r = O.adjust_bin(Request(json={"damaged": 3}), "A1")
check("orders.py:36 hasarlı ürün düşülmüyor", r["qty"] == 7 and get_bin("A1")["qty"] == 10, f"cevap {r['qty']}, veritabanı {get_bin('A1')['qty']}")

# orders.py:44 sevk irsaliyesi müşterinin sırasında değil
lines = [{"sku": "ELK-0002", "aisle": 4, "shelf": 1}, {"sku": "KTP-0001", "aisle": 1, "shelf": 2}]
r = O.pick_list(Request(json={"lines": lines}), 7)
check("orders.py:44 irsaliye sırası rota sırasına dönmüş", r["packing_slip"] == ["KTP-0001", "ELK-0002"], str(r["packing_slip"]))

# orders.py:50 kurallar her satırda diskten okunuyor
reads = []
real_load = rules.load_rules
orders.load_rules = lambda: (reads.append(1), real_load())[1]
created = []


class Resp:
    def raise_for_status(self):
        pass

    def json(self):
        return {"tracking_no": f"TRK{len(created)}"}


def post(url, **kw):
    created.append(kw["json"])  # karşı tarafta kayıt açıldı...
    if len(created) == 1:
        raise TimeoutError("cevap gelmedi")  # ...ama cevap gelmedi
    return Resp()


requests.post = post
retry.time.sleep = lambda s: None
r = O.pack(Request(json={"lines": [{"sku": "KTP-0001", "qty": 2}, {"sku": "KTP-0001", "qty": 1}, {"sku": "ELK-0002", "qty": 1}]}), 7)
check("orders.py:50 kural dosyası her satır için okunuyor", len(reads) == 3, f"{len(reads)} okuma")

# orders.py:51 alım kaydı iki kez açılıyor
check("orders.py:51 yeniden deneme ikinci (ücretli) alım kaydı açıyor", len(created) == 2, f"{len(created)} kayıt, takip {r['tracking_no']}")

# orders.py:56 komut enjeksiyonu
cmds = []
os.system = lambda c: cmds.append(c) or 0
O.print_label(Request(args={"printer": "depo1; rm -rf /var/labels"}), 7)
check("orders.py:56 yazıcı adı kabukta çalışıyor", "; rm -rf" in cmds[-1], cmds[-1])
done()
