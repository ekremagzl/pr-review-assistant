# Doğrulayıcı ajan: elle doğrulanmış bağlam hatalarına etkisi (gpt-oss:20b, Bölüm 2 RAG'lı)

Dünkü elle doğrulamada **D** (doğru bulundu) olan hatalar. Her hata için ±3 satırdaki bulgular ve doğrulayıcının kararı. **Kısmen** olanlarda doğru açıklayan bulgunun kalıp kalmadığı okunup işaretlenir.

**Özet:** 16 D hatasından 13 etkilenmedi, 2 kısmen, 1 kayboldu. Elle okuma: kısmen olan 2 hatada doğru açıklayan bulgu kaldı → iki ajanla **15/30** (tek ajanla 16/30).

### 04_cargo `cargo/routes/shipments.py:41` — kayboldu

**Hata (dünkü not):** notify liste bekliyor, metin harf harf dolaşılıyor

- ELENDİ satır 41 **notify fonksiyonuna tek string parametre gönderiliyor** — notify fonksiyonu `courier_ids` listesini bekler. Burada tek bir `courier_id` stringi gönderildiği için fonksiyon her karakteri ayrı kurye kimliği olarak işler, bu da hatalı bildirim kaydı oluşturur.
  - *Doğrulayıcı:* `notify` fonksiyonu `courier_ids` listesini bekler. Burada tek bir `courier_id` stringi gönderildiği için fonksiyon her karakteri ayrı kurye kimliği olarak işler, bu da hatalı bildirim kaydı oluşturur.

### 06_warehouse `warehouse/routes/orders.py:50` — kısmen

**Hata (dünkü not):** load_rules her satırda 2 MB'lık dosyayı okuyor

- ELENDİ satır 48 **`boxes` listesi oluşturulurken `append` yerine list comprehension kullanılabilir** — `for` döngüsüyle `boxes.append(...)` yapmak yerine doğrudan list comprehension ile oluşturmak okunabilirliği artırır.
  - *Doğrulayıcı:* `boxes` listesi oluşturulurken `append` yerine list comprehension kullanılabilir. Bu öneri sadece okunabilirlik ve küçük performans iyileştirmesi içerir, kritik bir hata değildir.
- kaldı satır 50 **Her satır için kurallar dosyası yeniden yükleniyor** — `load_rules()` fonksiyonu 2 MB’lık dosyayı okur; bu, her satır için tekrarlanır ve performansı düşürür.
- kaldı satır 51 **Retry mekanizması HTTP hatalarını yakalamıyor** — `with_retry` yalnızca `TimeoutError` ve `ConnectionError`’ı yakalar. `requests` kütüphanesi `requests.exceptions.RequestException` (örneğin `HTTPError`) fırlatır, bu yüzden yeniden deneme gerçekleşmez.

- [x] doğru açıklayan bulgu kaldı (Claude, 11 Aralık 2026)

### 07_tickets `tickets/routes/orders.py:34` — kısmen

**Hata (dünkü not):** set indekslenemez, TypeError

- ELENDİ satır 36 **transfer endpoint’inde yeni sahibin id’si kontrol edilmeden kullanılıyor** — `new_owner = db.query("SELECT id FROM users WHERE email = ?", (request.json["email"],))` sorgusu bir liste döndürür. `new_owner[0]["id"]` kullanmadan önce `new_owner`’in boş olmadığından emin olun. `if not new_owner:` kontrolü var ama `new_owner[0]`’e erişim hâlâ `IndexError` riskini taşır.
  - *Doğrulayıcı:* `new_owner = db.query("SELECT id FROM users WHERE email = ?", (request.json["email"],))` sorgusu bir liste döndürür. `new_owner[0]["id"]` kullanmadan önce `new_owner`’in boş olmadığından emin olun. `if not new_owner:` kontrolü var ama `new_owner[0]`’e erişim hâlâ `IndexError` riskini taşır.
- kaldı satır 34 **seats_for() çıktısı set olduğu için indeksleme hatası** — `seats_for(order_id)` bir `set` döndürür. `seats_for(order_id)[0]` ifadesi `TypeError: 'set' object is not subscriptable` hatasına yol açar. Ayrıca set sıralı olmadığı için “gate_seat” değeri belirsizdir.

- [x] doğru açıklayan bulgu kaldı (Claude, 11 Aralık 2026)
