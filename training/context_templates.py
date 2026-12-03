"""v4 eğitim verisi için BAĞLAM gerektiren hata şablonları (RAG).

Her şablonda iki parça var:
- helper: başka bir dosyada duran, PR'da değişmeyen kod (yardımcı fonksiyon, sabitler). Repo indekslenir,
  bu kod bota olduğu gibi RAG ile getirilir.
- caller: PR'da eklenen fonksiyon. buggy halinde hata ancak helper'a bakınca anlaşılır; clean halinde
  aynı iş doğru yapılmıştır (model "bağlam var ama sorun yok" demeyi de öğrenir).

Açıklamalar bağlama atıf yapar ("Bağlamdaki ... tanımına göre"). Böylece model bulguyu bağlamdaki koda
dayandırmayı öğrenir.

BİLEREK EĞİTİME KONMAYAN türler (ölçümün temiz kalması için):
- eval/rag_cases/01_shop_admin demosundaki 5 bağlam türü: eksik yetki dekoratörü (komşu metotlarda var),
  sahiplik kontrolü eksikliği, None dönebilen yardımcının sonucunu kontrolsüz kullanma, ters argüman sırası,
  güvensiz (MD5) yardımcı fonksiyon.
- eval/rag_cases/02_hotel_booking demosundaki 4 bağlam türü: dahil/hariç bitiş tarihi, False dönen yardımcının
  sonucunu yok sayma, yanlış durum değeri, iç kullanıma özel (kimlik) verisini API'den döndürme. Demodaki 5. tür
  (saat dilimli/dilimsiz datetime) tek fonksiyonluk haliyle bug_templates.py'de var, yani görülmüş sayılır.
- eval/cases'teki 15 "görülmeyen tür" (eval/README.md), ör. eksik admin yetki kontrolü, path traversal.
"""

from dataclasses import dataclass, field

BUG_MARK = "# <BUG>"


@dataclass
class ContextTemplate:
    key: str
    category: str
    severity: str
    title: str
    explanation: str
    suggestion: str
    helper_path: str          # ör. "$pkg/billing.py"
    helper: str               # helper dosyasının içeriği
    buggy: str                # PR'da eklenen fonksiyon (hatalı); hatalı satırda # <BUG>
    clean: str                # aynı fonksiyonun doğru hali
    imports: tuple[str, ...] = ()   # hatalı halde caller dosyasına eklenen import satırları
    clean_imports: tuple[str, ...] | None = None  # doğru halde (None: imports ile aynı). Hatalı halde kullanılmayan
                                                  # bir import ipucu vermesin diye ayrı tutulur.
    siblings: str = ""        # caller dosyasının PR'dan ÖNCEKİ halinde duran komşu fonksiyonlar (kural örneği)
    siblings_imports: tuple[str, ...] = ()
    needs: tuple[str, ...] = ("$helper",)  # etiket geçerli olsun diye bağlamda bulunması gereken adlar (biri yeter)
    is_async: bool = False
    slots: dict[str, list[str]] = field(default_factory=dict)


C = ContextTemplate

CONTEXT_TEMPLATES: list[ContextTemplate] = [
    # ------------------------------------------------------------------ birim uyuşmazlığı
    C(
        "ctx_unit_cents", "bug_risk", "high",
        "Tutar yanlış birimde gönderiliyor",
        "Bağlamdaki $helper ($hmod) tutarı kuruş cinsinden tam sayı bekliyor; burada TL cinsinden ondalıklı $amount "
        "değeri doğrudan veriliyor. Müşteriden 100 kat az ücret alınır.",
        "Tutarı kuruşa çevirip verin: $helper($cust, int(round($amount * 100)))",
        "$pkg/payments.py",
        '''def $helper(customer_id, amount_cents):
    """Müşteriden ödeme alır. amount_cents: KURUŞ cinsinden tam sayı (ör. 12,50 TL -> 1250)."""
    if not isinstance(amount_cents, int):
        raise TypeError("amount_cents tam sayı olmalı")
    return _gateway.charge(customer_id, amount_cents)
''',
        buggy='''def $fn($cust, $amount):
    if $amount <= 0:
        raise ValueError("tutar pozitif olmalı")
    receipt = $helper($cust, $amount)  # <BUG>
    return receipt
''',
        clean='''def $fn($cust, $amount):
    if $amount <= 0:
        raise ValueError("tutar pozitif olmalı")
    receipt = $helper($cust, int(round($amount * 100)))
    return receipt
''',
        imports=("from $pkg.payments import $helper",),
        slots={"helper": ["charge_customer", "capture_payment", "bill_account"],
               "cust": ["customer_id", "account_id", "payer_id"], "amount": ["total", "amount", "price_tl"]},
    ),
    C(
        "ctx_unit_timeout_ms", "bug_risk", "medium",
        "Zaman aşımı yanlış birimde",
        "Bağlamdaki $helper ($hmod) timeout değerini milisaniye olarak alıyor; burada saniye cinsinden "
        "timeout_seconds ($secs) veriliyor. İş $secs ms sonra, yani neredeyse hemen zaman aşımına düşer.",
        "Milisaniyeye çevirin: $helper($job, timeout_seconds * 1000)",
        "$pkg/jobs.py",
        '''def $helper(job, timeout):
    """İşi çalıştırır ve sonucunu bekler. timeout: MİLİSANİYE cinsinden."""
    deadline = _clock() + timeout / 1000
    return _runner.run(job, deadline=deadline)
''',
        buggy='''def $fn($job):
    timeout_seconds = $secs
    $var = $helper($job, timeout_seconds)  # <BUG>
    return $var.output
''',
        clean='''def $fn($job):
    timeout_seconds = $secs
    $var = $helper($job, timeout_seconds * 1000)
    return $var.output
''',
        imports=("from $pkg.jobs import $helper",),
        slots={"helper": ["run_and_wait", "execute_job", "wait_for_job"], "job": ["job", "task", "work_item"],
               "secs": ["30", "60", "10", "120"], "var": ["result", "outcome", "res"]},
    ),
    # ------------------------------------------------------------------ dönüş/istisna sözleşmesi
    C(
        "ctx_raises_not_none", "bug_risk", "medium",
        "Kontrol hiç çalışmaz: fonksiyon None değil istisna fırlatıyor",
        "Bağlamdaki $helper ($hmod) kayıt bulunamazsa None döndürmüyor, $exc fırlatıyor. Bu yüzden "
        "'is None' kontrolü hiç çalışmaz ve istisna yakalanmadan yukarı çıkar.",
        "Çağrıyı try/except $exc ile sarın ve varsayılan değeri except bloğunda döndürün.",
        "$pkg/repository.py",
        '''class $exc(Exception):
    pass


def $helper(record_id):
    """Kaydı döndürür. Kayıt yoksa $exc fırlatır (None döndürmez)."""
    row = _db.get(record_id)
    if row is None:
        raise $exc(record_id)
    return row
''',
        buggy='''def $fn($arg):
    record = $helper($arg)
    if record is None:  # <BUG>
        return {"status": "missing"}
    return {"status": "ok", "data": record}
''',
        clean='''def $fn($arg):
    try:
        record = $helper($arg)
    except $exc:
        return {"status": "missing"}
    return {"status": "ok", "data": record}
''',
        imports=("from $pkg.repository import $helper",),
        clean_imports=("from $pkg.repository import $exc, $helper",),
        slots={"helper": ["load_record", "fetch_entity", "read_item"], "exc": ["NotFoundError", "RecordMissing", "DoesNotExist"],
               "arg": ["record_id", "entity_id", "item_id"]},
    ),
    C(
        "ctx_returns_tuple", "bug_risk", "high",
        "Fonksiyonun döndürdüğü demet liste gibi kullanılıyor",
        "Bağlamdaki $helper ($hmod) (kayıtlar, toplam_sayı) demeti döndürüyor. Döngü kayıtlar yerine bu iki "
        "elemanın üzerinde dönüyor; ilk turda liste, ikinci turda sayı gelir ve kod hata verir.",
        "Demeti açın: $items, _ = $helper(page=$page)",
        "$pkg/listing.py",
        '''def $helper(page=1, per_page=50):
    """Bir sayfa kayıt döndürür: (kayıt_listesi, toplam_kayıt_sayısı)."""
    total = _db.count()
    rows = _db.slice((page - 1) * per_page, per_page)
    return rows, total
''',
        buggy='''def $fn($page):
    names = []
    for row in $helper(page=$page):  # <BUG>
        names.append(row["name"])
    return names
''',
        clean='''def $fn($page):
    $items, _ = $helper(page=$page)
    return [row["name"] for row in $items]
''',
        imports=("from $pkg.listing import $helper",),
        slots={"helper": ["fetch_page", "list_page", "paginate_rows"], "page": ["page", "page_no"],
               "items": ["rows", "records", "entries"]},
    ),
    C(
        "ctx_bytes_vs_str", "bug_risk", "medium",
        "bytes ile str karşılaştırılıyor, sonuç hep False",
        "Bağlamdaki $helper ($hmod) değeri bytes olarak döndürüyor; burada str ile karşılaştırılıyor. "
        "Python'da b'on' == 'on' her zaman False olduğu için özellik hiç açılmaz.",
        "Değeri çözüp karşılaştırın: $helper(key).decode() == \"on\" ya da b\"on\" ile karşılaştırın.",
        "$pkg/cache.py",
        '''def $helper(key):
    """Önbellekteki ham değeri döndürür. Dönüş tipi: bytes (yoksa None)."""
    return _redis.get(key)
''',
        buggy='''def $fn($flag):
    key = f"feature:{$flag}"
    return $helper(key) == "on"  # <BUG>
''',
        clean='''def $fn($flag):
    key = f"feature:{$flag}"
    value = $helper(key)
    return value is not None and value.decode() == "on"
''',
        imports=("from $pkg.cache import $helper",),
        slots={"helper": ["cache_get", "get_raw", "read_cached"], "flag": ["name", "feature", "flag_name"]},
    ),
    # ------------------------------------------------------------------ paylaşılan durum
    C(
        "ctx_shared_cache_mutation", "bug_risk", "high",
        "Paylaşılan önbellek listesi değiştiriliyor",
        "Bağlamdaki $helper ($hmod) modül seviyesindeki önbellek listesinin kendisini döndürüyor, kopyasını değil. "
        "Buradaki append bütün çağıranlar için önbelleği kalıcı olarak değiştirir.",
        "Önce kopyalayın: $var = list($helper())",
        "$pkg/settings.py",
        '''_CACHE = None


def $helper():
    """Varsayılan kuralları döndürür. Dönen liste önbellekteki listenin KENDİSİDİR; değiştirmeyin."""
    global _CACHE
    if _CACHE is None:
        _CACHE = _load_rules_from_disk()
    return _CACHE
''',
        buggy='''def $fn($extra):
    $var = $helper()
    $var.append($extra)  # <BUG>
    return $var
''',
        clean='''def $fn($extra):
    $var = list($helper())
    $var.append($extra)
    return $var
''',
        imports=("from $pkg.settings import $helper",),
        slots={"helper": ["default_rules", "get_rules", "base_filters"], "var": ["rules", "filters", "checks"],
               "extra": ["rule", "extra_rule", "new_filter"]},
    ),
    # ------------------------------------------------------------------ güvenli olmayan yardımcı
    C(
        "ctx_unescaped_helper", "security", "high",
        "Kaçışsız yardımcı kullanıcı girdisiyle çağrılıyor (XSS)",
        "Bağlamdaki $helper ($hmod) HTML'i kaçış yapmadan yerleştiriyor ve yalnızca güvenilir içerik için. "
        "Burada kullanıcıdan gelen $arg veriliyor; saldırgan sayfaya script ekleyebilir.",
        "Kullanıcı girdisi için kaçış yapan $safe fonksiyonunu kullanın.",
        "$pkg/html.py",
        '''import html


def $helper(template, value):
    """Değeri KAÇIŞ YAPMADAN yerleştirir. Sadece kod içinde üretilmiş, güvenilir HTML için."""
    return template.replace("{{value}}", value)


def $safe(template, value):
    """Değeri HTML kaçışıyla yerleştirir. Kullanıcı girdisi için bunu kullanın."""
    return template.replace("{{value}}", html.escape(value))
''',
        buggy='''def $fn(request):
    $arg = request.args.get("q", "")
    return $helper("<p>Aranan: {{value}}</p>", $arg)  # <BUG>
''',
        clean='''def $fn(request):
    $arg = request.args.get("q", "")
    return $safe("<p>Aranan: {{value}}</p>", $arg)
''',
        imports=("from $pkg.html import $helper",),
        clean_imports=("from $pkg.html import $safe",),
        slots={"helper": ["render_raw", "insert_trusted", "fill_unsafe"], "safe": ["render_escaped", "insert_text", "fill_safe"],
               "arg": ["query", "term", "search_text"]},
    ),
    # ------------------------------------------------------------------ kaynak yönetimi
    C(
        "ctx_resource_release", "performance", "high",
        "Havuzdan alınan bağlantı geri verilmiyor",
        "Bağlamdaki $helper ($hmod) havuzdan bağlantı alıyor ve çağıranın $release ile geri vermesini istiyor. "
        "Burada geri verilmiyor; her çağrıda bir bağlantı sızar ve havuz kısa sürede tükenir.",
        "try/finally ile her durumda $release(conn) çağırın.",
        "$pkg/pool.py",
        '''def $helper():
    """Havuzdan bir bağlantı alır. Çağıran, işi bitince $release(conn) ile GERİ VERMELİDİR."""
    return _POOL.get(timeout=5)


def $release(conn):
    _POOL.put(conn)
''',
        buggy='''def $fn($arg):
    conn = $helper()  # <BUG>
    rows = conn.execute("SELECT * FROM $table WHERE id = ?", ($arg,)).fetchall()
    return rows
''',
        clean='''def $fn($arg):
    conn = $helper()
    try:
        return conn.execute("SELECT * FROM $table WHERE id = ?", ($arg,)).fetchall()
    finally:
        $release(conn)
''',
        imports=("from $pkg.pool import $helper",),
        clean_imports=("from $pkg.pool import $helper, $release",),
        slots={"helper": ["acquire_connection", "get_conn", "checkout"], "release": ["release_connection", "put_conn", "checkin"],
               "arg": ["record_id", "row_id", "key"]},
    ),
    C(
        "ctx_n_plus_one_helper", "performance", "medium",
        "Döngüde tek tek sorgu atan yardımcı çağrılıyor (N+1)",
        "Bağlamdaki $helper ($hmod) her çağrıda veritabanına ayrı bir sorgu atıyor; döngüde çağrılınca öğe sayısı kadar "
        "sorgu oluşur. Aynı modülde toplu çalışan $batch var.",
        "Tek sorguyla alın: prices = $batch([i[\"id\"] for i in $items])",
        "$pkg/catalog.py",
        '''def $helper(product_id):
    """Tek ürünün fiyatı. Her çağrı veritabanına bir sorgu atar."""
    return _db.query_one("SELECT price FROM products WHERE id = ?", (product_id,))["price"]


def $batch(product_ids):
    """Birden çok ürünün fiyatı tek sorguyla: {id: fiyat}."""
    rows = _db.query("SELECT id, price FROM products WHERE id IN (%s)" % ",".join("?" * len(product_ids)), product_ids)
    return {r["id"]: r["price"] for r in rows}
''',
        buggy='''def $fn($items):
    total = 0
    for item in $items:
        total += $helper(item["id"]) * item["qty"]  # <BUG>
    return total
''',
        clean='''def $fn($items):
    prices = $batch([item["id"] for item in $items])
    return sum(prices[item["id"]] * item["qty"] for item in $items)
''',
        imports=("from $pkg.catalog import $helper",),
        clean_imports=("from $pkg.catalog import $batch",),
        needs=("$helper", "$batch"),
        slots={"helper": ["get_price", "price_of", "lookup_price"], "batch": ["get_prices", "prices_of", "lookup_prices"],
               "items": ["items", "lines", "cart_items"]},
    ),
    C(
        "ctx_default_limit", "bug_risk", "medium",
        "Varsayılan sayfa sınırı yüzünden toplam eksik hesaplanıyor",
        "Bağlamdaki $helper ($hmod) varsayılan olarak en fazla 100 kayıt döndürüyor. Burada bütün kayıtların toplamı "
        "bekleniyor; 100'den fazla kayıt varsa sonuç sessizce eksik çıkar.",
        "Toplam için $total_fn kullanın ya da bütün sayfaları dolaşın.",
        "$pkg/reports.py",
        '''def $helper(account_id, limit=100):
    """Hesabın en yeni hareketleri, en fazla `limit` kayıt."""
    return _db.query("SELECT * FROM movements WHERE account_id = ? ORDER BY ts DESC LIMIT ?", (account_id, limit))


def $total_fn(account_id):
    """Hesabın bütün hareketlerinin toplamı (tek sorgu)."""
    return _db.query_one("SELECT SUM(amount) AS s FROM movements WHERE account_id = ?", (account_id,))["s"] or 0
''',
        buggy='''def $fn($acct):
    movements = $helper($acct)
    return sum(m["amount"] for m in movements)  # <BUG>
''',
        clean='''def $fn($acct):
    return $total_fn($acct)
''',
        imports=("from $pkg.reports import $helper",),
        clean_imports=("from $pkg.reports import $total_fn",),
        slots={"helper": ["recent_movements", "list_movements", "latest_entries"], "total_fn": ["movement_total", "sum_movements", "balance_of"],
               "acct": ["account_id", "acct_id", "wallet_id"]},
    ),
    # ------------------------------------------------------------------ imza / sabitler
    C(
        "ctx_missing_required_arg", "bug_risk", "high",
        "Zorunlu parametre verilmemiş",
        "Bağlamdaki $helper ($hmod) imzası ($p1, $p2, currency) ve currency'nin varsayılanı yok. "
        "Bu çağrı çalışma anında TypeError verir.",
        "Para birimini de verin: $helper($a1, $a2, currency=\"TRY\")",
        "$pkg/invoices.py",
        '''def $helper($p1, $p2, currency):
    """Fatura oluşturur. currency zorunludur (ör. "TRY", "EUR")."""
    return _store.insert({"$p1": $p1, "$p2": $p2, "currency": currency})
''',
        buggy='''def $fn($a1, $a2):
    invoice = $helper($a1, $a2)  # <BUG>
    return invoice["id"]
''',
        clean='''def $fn($a1, $a2):
    invoice = $helper($a1, $a2, currency="TRY")
    return invoice["id"]
''',
        imports=("from $pkg.invoices import $helper",),
        slots={"helper": ["create_invoice", "issue_invoice", "new_invoice"], "p1": ["customer_id"], "p2": ["lines"],
               "a1": ["cid", "customer", "buyer_id"], "a2": ["items", "lines", "rows"]},
    ),
    # ------------------------------------------------------------------ async
    C(
        "ctx_async_not_awaited", "bug_risk", "high",
        "async fonksiyon await edilmeden çağrılıyor",
        "Bağlamdaki $helper ($hmod) bir async fonksiyon; burada await edilmeden çağrılıyor. Fonksiyon hiç "
        "çalışmaz, sadece bir coroutine nesnesi oluşur ve bildirim gönderilmez.",
        "await $helper(...) yazın.",
        "$pkg/notify.py",
        '''async def $helper(user_id, text):
    """Kullanıcıya anlık bildirim gönderir."""
    async with _client() as c:
        await c.post("/push", json={"user": user_id, "text": text})
''',
        buggy='''async def $fn($uid, $msg):
    await _audit("notify", $uid)
    $helper($uid, $msg)  # <BUG>
    return True
''',
        clean='''async def $fn($uid, $msg):
    await _audit("notify", $uid)
    await $helper($uid, $msg)
    return True
''',
        imports=("from $pkg.notify import $helper",),
        is_async=True,
        slots={"helper": ["send_push", "push_notification", "notify_user"], "uid": ["user_id", "uid", "member_id"],
               "msg": ["text", "message", "body"]},
    ),
    # ------------------------------------------------------------------ dosyadaki kural (komşu fonksiyonlar)
    C(
        "ctx_missing_validation", "bug_risk", "medium",
        "Kayıttan önce doğrulama yapılmıyor",
        "Bu dosyadaki diğer kaydetme fonksiyonları (bağlamdaki $sib1 ve $sib2) veriyi kaydetmeden önce $validator ile "
        "doğruluyor. Yeni fonksiyon doğrulamadan kaydediyor; eksik ya da hatalı veri veritabanına girebilir.",
        "Kaydetmeden önce $validator(data, $schema) çağırın.",
        "$pkg/validation.py",
        '''def $validator(data, schema):
    """Zorunlu alanları ve tipleri kontrol eder; hatada ValueError fırlatır."""
    for name, typ in schema.items():
        if not isinstance(data.get(name), typ):
            raise ValueError(f"{name} alanı geçersiz")
''',
        siblings='''def $sib1(data):
    $validator(data, {"name": str, "email": str})
    return _db.insert("customers", data)


def $sib2(data):
    $validator(data, {"title": str, "price": float})
    return _db.insert("products", data)
''',
        buggy='''def $fn(data):
    return _db.insert("$table", data)  # <BUG>
''',
        clean='''def $fn(data):
    $validator(data, $schema)
    return _db.insert("$table", data)
''',
        siblings_imports=("from $pkg.validation import $validator",),
        needs=("$sib1", "$sib2"),
        slots={"validator": ["validate", "check_payload", "ensure_valid"], "sib1": ["save_customer", "create_customer"],
               "sib2": ["save_product", "create_product"], "schema": ['{"code": str, "rate": float}', '{"label": str}']},
    ),
]

PACKAGES = ["app", "core", "service", "backend", "shop", "billing", "platform", "api"]
