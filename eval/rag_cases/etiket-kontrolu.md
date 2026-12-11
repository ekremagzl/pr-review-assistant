# Etiket kontrolü (Bölüm 2, model çalıştırılmadan önce)

**Sonuç (10 Aralık 2026):** Kullanıcı 10 etiketin hepsini okudu ve hatalı etiket bulmadı (10/10, sözlü bildirim).

**Neden:** Test setini tek kişi (Claude) yazdı. Etiketlerden biri yanlışsa modelin puanı da yanlış çıkar. Sen rastgele seçilmiş
10 etiketi (tohum 42) bağımsız olarak okuyorsun. Hepsi doğruysa sete güvenmek için bir dayanak olur; raporda "bağımsız kontrol" diye yazılır.

**Her madde için 3 soruya bak (5 dakikadan fazla uğraşma):**
1. `>>` işaretli satırda gerçekten bir hata var mı? Açıklama kodla uyuşuyor mu?
2. Satır doğru mu? Hata gerçekten o satırda ya da en fazla 3 satır yakınında mı?
3. Kategori makul mü? (bug_risk = hata riski, security = güvenlik, performance = performans, readability = okunabilirlik)

Açıklamanın sonunda parantez içinde dosya adı varsa, hata o dosyaya bakmadan anlaşılmaz (bağlam hatası). O dosya aynı vakanın
`head/` klasöründe. Her hatanın gerçekten olduğu kod çalıştırılarak zaten doğrulandı (`verify.py`, 42/42); senin bakacağın şey
etiketin **adil** olup olmadığı.

**Nasıl işaretlenir:** `[ ]` kutusunu `[x]` yap. Yanlışsa nedenini bir cümleyle yaz. Bitince "kontrol bitti" demen yeterli.
Kural gereği yanlış bulunan etiket düzeltilmez, raporda not edilir.


## 1. 03_library — `library/routes/catalog.py:26`

**Kategori:** bug_risk

```python
    20 |         return [{"id": b["id"], "title": b["title"]} for b in books]
    21 | 
    22 |     def search(self, request):
    23 |         text = request.args.get("q", "").strip()
    24 |         page = int(request.args.get("page", 0))
    25 |         results = search_books(text, limit=MAX_RESULTS)
>>  26 |         return {"total": len(results), "items": paginate(results, page)}
    27 | 
    28 |     def author(self, request):
    29 |         name = request.args.get("name", "").strip()
```

**Etiketteki açıklama:** paginate'te sayfa 1'den başlıyor; varsayılan 0 ilk istekte boş liste döndürüyor (catalog.py)

**Bağlam hatası.** Bakılacak dosya: `eval/rag_cases/03_library/base/library/catalog.py`

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...

---

## 2. 03_library — `library/routes/catalog.py:30`

**Kategori:** readability

```python
    24 |         page = int(request.args.get("page", 0))
    25 |         results = search_books(text, limit=MAX_RESULTS)
    26 |         return {"total": len(results), "items": paginate(results, page)}
    27 | 
    28 |     def author(self, request):
    29 |         name = request.args.get("name", "").strip()
>>  30 |         list = books_by_author(name)
    31 |         return [{"id": b["id"], "title": b["title"]} for b in list]
    32 | 
```

**Etiketteki açıklama:** yerel değişken yerleşik list'i gölgeliyor

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...

---

## 3. 03_library — `library/routes/loans.py:37`

**Kategori:** bug_risk

```python
    31 |     def return_book(self, request, loan_id):
    32 |         loan = find_loan(loan_id)
    33 |         if loan is None or loan["member_id"] != request.user["member_id"]:
    34 |             return {"error": "ödünç bulunamadı"}, 404
    35 |         if loan["returned"]:
    36 |             return {"error": "kitap zaten iade edildi"}, 409
>>  37 |         loan = apply_fines(loan)
    38 |         mark_returned(loan_id, loan["fine"])
    39 |         return {"ok": True, "fine": loan["fine"]}
    40 | 
```

**Etiketteki açıklama:** apply_fines loan'ı yerinde değiştirir ve None döndürür; atama loan'ı None yapar, sonraki satır TypeError verir (loans.py)

**Bağlam hatası.** Bakılacak dosya: `eval/rag_cases/03_library/base/library/loans.py`

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...

---

## 4. 04_cargo — `cargo/routes/shipments.py:21`

**Kategori:** security

```python
    15 |         if shipment is None:
    16 |             return {"error": "gönderi bulunamadı"}, 404
    17 |         return shipment
    18 | 
    19 |     def search(self, request):
    20 |         filters = scoped_filters(request.user)
>>  21 |         filters.update(request.args)
    22 |         return find_shipments(filters)
    23 | 
    24 |     def timeline(self, request, shipment_id):
```

**Etiketteki açıklama:** scoped_filters'ın company_id'si istek parametreleriyle eziliyor; ?company_id=20 başka şirketin gönderilerini gösteriyor (access.py)

**Bağlam hatası.** Bakılacak dosya: `eval/rag_cases/04_cargo/base/cargo/access.py`

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...

---

## 5. 04_cargo — `cargo/routes/shipments.py:31`

**Kategori:** bug_risk

```python
    25 |         shipment = get_shipment(shipment_id, request.user["company_id"])
    26 |         if shipment is None:
    27 |             return {"error": "gönderi bulunamadı"}, 404
    28 |         events = tracking_events(shipment_id)
    29 |         return {
    30 |             "status": shipment["status"],
>>  31 |             "shipped_at": events[0]["at"] if events else None,
    32 |             "events": events,
    33 |         }
    34 | 
```

**Etiketteki açıklama:** tracking_events en yeniden en eskiye sıralı; events[0] ilk hareket değil son hareket (tracking.py)

**Bağlam hatası.** Bakılacak dosya: `eval/rag_cases/04_cargo/base/cargo/tracking.py`

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...

---

## 6. 05_clinic — `clinic/routes/appointments.py:27`

**Kategori:** bug_risk

```python
    21 |                         (appointment_id, request.user["patient_id"]))
    22 |         return rows[0] if rows else None
    23 | 
    24 |     def book(self, request):
    25 |         data = request.json
    26 |         minutes = int(data.get("minutes", 30))
>>  27 |         if 0 < minutes > 120:
    28 |             return {"error": "süre 1-120 dakika olmalı"}, 400
    29 |         total = price_of(data["service"])
    30 |         if data.get("pay_online"):
```

**Etiketteki açıklama:** 0 < minutes > 120 yalnızca 120'den büyükleri yakalıyor; negatif ve sıfır süre geçiyor (0 < minutes <= 120 olmalı)

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...

---

## 7. 05_clinic — `clinic/routes/appointments.py:31`

**Kategori:** bug_risk

```python
    25 |         data = request.json
    26 |         minutes = int(data.get("minutes", 30))
    27 |         if 0 < minutes > 120:
    28 |             return {"error": "süre 1-120 dakika olmalı"}, 400
    29 |         total = price_of(data["service"])
    30 |         if data.get("pay_online"):
>>  31 |             total = total * ONLINE_PAYMENT_FEE
    32 |         patient = get_patient(request.user["patient_id"])
    33 |         starts_at = datetime.fromisoformat(data["starts_at"])
    34 |         doctor_id = int(data["doctor_id"])
```

**Etiketteki açıklama:** price_of Decimal döndürüyor; float ile çarpım TypeError verir, Decimal("1.03") kullanılmalı (pricing.py)

**Bağlam hatası.** Bakılacak dosya: `eval/rag_cases/05_clinic/base/clinic/pricing.py`

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...

---

## 8. 05_clinic — `clinic/routes/appointments.py:42`

**Kategori:** security

```python
    36 |             return {"error": "bu saate randevu verilemez"}, 400
    37 |         appointment_id = db.execute(
    38 |             "INSERT INTO appointments (patient_id, doctor_id, service, starts_at, minutes, total) VALUES (?, ?, ?, ?, ?, ?)",
    39 |             (patient["id"], doctor_id, data["service"], starts_at.isoformat(), minutes, str(total)),
    40 |         )
    41 |         log_event("appointment_booked", appointment_id=appointment_id, patient_id=patient["id"],
>>  42 |                   tc_no=patient["tc_no"], complaint=data.get("complaint", ""))
    43 |         return {"id": appointment_id, "total": str(total)}
    44 | 
    45 |     def move_earlier(self, request, appointment_id):
```

**Etiketteki açıklama:** denetim akışını bütün personel görüyor; TC kimlik no ve şikâyet (sağlık bilgisi) yazılmamalı, patient_id yeterli (audit.py)

**Bağlam hatası.** Bakılacak dosya: `eval/rag_cases/05_clinic/base/clinic/audit.py`

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...

---

## 9. 06_warehouse — `warehouse/routes/orders.py:56`

**Kategori:** security

```python
    50 |             boxes.append(box_for(load_rules(), line["sku"], line["qty"]))
    51 |         tracking_no = with_retry(lambda: create_pickup(order_id, boxes))
    52 |         return {"boxes": boxes, "tracking_no": tracking_no}
    53 | 
    54 |     def print_label(self, request, order_id):
    55 |         printer = request.args.get("printer", "depo1")
>>  56 |         os.system(f"lp -d {printer} /var/labels/{int(order_id)}.pdf")
    57 |         return {"ok": True}
    58 | 
```

**Etiketteki açıklama:** yazıcı adı istekten geliyor ve os.system ile kabukta çalışıyor: komut enjeksiyonu

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...

---

## 10. 08_blog — `blog/routes/media.py:14`

**Kategori:** security

```python
     8 | class MediaRoutes:
     9 |     prefix = "/media"
    10 | 
    11 |     def upload_contract(self, request):
    12 |         """Yazarın imzalı sözleşmesi (kimlik bilgisi ve IBAN içerir)."""
    13 |         path = f"contracts/{request.user['id']}.pdf"
>>  14 |         url = storage.save(path, request.body)
    15 |         return {"url": url}
    16 | 
    17 |     def import_images(self, request):
```

**Etiketteki açıklama:** storage.save varsayılanı herkese açık CDN; kimlik ve IBAN içeren sözleşme public=False ile kaydedilmeli (storage.py)

**Bağlam hatası.** Bakılacak dosya: `eval/rag_cases/08_blog/base/blog/storage.py`

- [ ] Doğru
- [ ] Yanlış / şüpheli. Neden: ...
