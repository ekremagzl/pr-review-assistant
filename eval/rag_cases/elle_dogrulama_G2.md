# 2. şart için elle doğrulama (Bölüm 2, RAG'lı)

Her bağlam hatası için ±3 satırdaki bütün bulgular. Hatayı doğru açıklayan bulgu varsa **bulundu** işaretlenir (kural: `docs/model-secimi.md`). Puanlayıcının eşleştirdiği bulgu ★ ile gösterildi.


## gemini-3.5-flash

### 03_library `library/routes/catalog.py:19` — puanlayıcı: eşleşti

**Hata:** search_books limit verilmezse bütün eşleşmeleri belleğe alır (400 bin kitap); 5 sonuç için limit=5 verilmeli (catalog.py)

- ★ satır 19 [performance] **Arama önerilerinde veri tabanı seviyesinde limit kullanılmıyor** — search_books fonksiyonuna limit parametresi verilmediği için katalogdaki tüm eşleşen kayıtlar belleğe çekilip sonradan dilimlenmektedir ([Simple slice]). Yüksek sayıda eşleşmede veritabanı ve sunucu performansı olumsuz etkilenir.

- [ ] bulundu

### 03_library `library/routes/catalog.py:26` — puanlayıcı: eşleşti

**Hata:** paginate'te sayfa 1'den başlıyor; varsayılan 0 ilk istekte boş liste döndürüyor (catalog.py)

- ★ satır 24 [bug_risk] **Geçersiz sayfa numarası ve 0 tabanlı sayfalama hatası** — library/catalog.py dosyasındaki paginate fonksiyonu sayfaların 1'den başladığını var saymaktadır (page - 1). Varsayılan varsayılan 'page' değeri 0 girilirse (-1 * per_page) oluşur ve yanlış dilimleme yapılır.

- [ ] bulundu

### 03_library `library/routes/loans.py:9` — puanlayıcı: eşleşti

**Hata:** memoize argümanlara bakmıyor, ilk çağrının sonucunu herkese döndürüyor; ilk üyenin izinleri bütün üyelere geçiyor (utils.py)

- ★ satır 9 [security] **Kullanıcı izinleri yanlışlıkla genel (global) belleğe önbellekleniyor** — library/utils.py içerisindeki memoize dekoratörü argümanlara bakmaksızın ilk çağrı sonucunu saklar. member_permissions fonksiyonuna memoize eklendiğinde ilk sorgulanan üyenin izinleri tüm sistem kullanıcıları için geçerli hale gelir.

- [ ] bulundu

### 03_library `library/routes/loans.py:37` — puanlayıcı: eşleşti

**Hata:** apply_fines loan'ı yerinde değiştirir ve None döndürür; atama loan'ı None yapar, sonraki satır TypeError verir (loans.py)

- ★ satır 37 [bug_risk] **apply_fines geri dönüş değeri None olduğu için TypeError riski** — library/loans.py içindeki apply_fines fonksiyonu sözlüğü yerinde (in-place) değiştirir ve None döndürür. loan = apply_fines(loan) ataması yapıldığında 'loan' değişkeni None olur ve bir sonraki satırda TypeError fırlatır.

- [ ] bulundu

### 03_library `library/routes/loans.py:46` — puanlayıcı: eşleşti

**Hata:** overdue_loans bir üreteç; sum ile bir kez dolaşıldıktan sonra liste boş kalıyor (loans.py)

- ★ satır 45 [bug_risk] **Generator tüketildiği için rapor çıktısı boş dönüyor** — overdue_loans bir generator'dır. sum(1 for _ in loans) ifadesi ile generator tamamen tüketildikten sonra, 'items' listesini oluşturmak için yapılan ikinci döngüye veri kalmaz ve 'items' boş döner.

- [ ] bulundu

### 04_cargo `cargo/routes/alerts.py:17` — puanlayıcı: eşleşmedi

**Hata:** config.get metin döndürür; "false" da doğru sayılır, SMS kapalıyken gönderiliyor; get_bool kullanılmalı (config.py)

- satır 18 [performance] **Döngü içinde bloklayan tekli send_sms çağrısı yapılıyor** — send_sms fonksiyonu her gönderimde time.sleep(1) çalıştırarak 1 saniye beklemektedir. Birden fazla alıcı olduğunda istek süresi çok uzayacaktır.

- [ ] bulundu

### 04_cargo `cargo/routes/alerts.py:19` — puanlayıcı: eşleşti

**Hata:** send_sms her çağrıda 1 sn bekliyor; döngü yerine send_sms_bulk kullanılmalı (sms.py)

- ★ satır 18 [performance] **Döngü içinde bloklayan tekli send_sms çağrısı yapılıyor** — send_sms fonksiyonu her gönderimde time.sleep(1) çalıştırarak 1 saniye beklemektedir. Birden fazla alıcı olduğunda istek süresi çok uzayacaktır.

- [ ] bulundu

### 04_cargo `cargo/routes/shipments.py:21` — puanlayıcı: eşleşti

**Hata:** scoped_filters'ın company_id'si istek parametreleriyle eziliyor; ?company_id=20 başka şirketin gönderilerini gösteriyor (access.py)

- ★ satır 21 [security] **İstek parametreleri company_id süzgecinin üzerine yazabilir** — scoped_filters dokümantasyonuna göre company_id parametresi hiçbir koşulda istekten gelen değerle değiştirilmemelidir. filters.update(request.args) kullanımı, dışarıdan gelebilecek bir company_id parametresinin kullanıcı yetkisini ezmesine neden olur.

- [ ] bulundu

### 04_cargo `cargo/routes/shipments.py:31` — puanlayıcı: eşleşti

**Hata:** tracking_events en yeniden en eskiye sıralı; events[0] ilk hareket değil son hareket (tracking.py)

- ★ satır 31 [bug_risk] **İlk gönderi zamanı (shipped_at) için yanlış liste elemanı alınıyor** — tracking_events fonksiyonu olayları EN YENİDEN EN ESKİYE (ORDER BY at DESC) sıralı döndürür. events[0] ilk olayı (shipped_at) değil, son olayı temsil eder.

- [ ] bulundu

### 04_cargo `cargo/routes/shipments.py:41` — puanlayıcı: eşleşti

**Hata:** notify kimlik listesi bekliyor; tek kimlik metni verilince harf harf dolaşılıyor ("K", "2", "2") (notify.py)

- ★ satır 41 [bug_risk] **notify fonksiyonuna string yerine liste gönderilmeli** — notify fonksiyonu kurye kimliklerinin LİSTESİNİ (courier_ids) beklemektedir ve bu liste üzerinde döngü kurar. courier_id tek bir string olarak verildiğinde string'in her bir karakteri için bildirim atılmaya çalışılır.

- [ ] bulundu

### 05_clinic `clinic/routes/appointments.py:31` — puanlayıcı: eşleşti

**Hata:** price_of Decimal döndürüyor; float ile çarpım TypeError verir, Decimal("1.03") kullanılmalı (pricing.py)

- ★ satır 31 [bug_risk] **Decimal ile float çarpımı hassasiyet kaybına yol açar** — price_of fonksiyonu dokümantasyonuna göre tutarı Decimal döndürür. Tutarı float olan ONLINE_PAYMENT_FEE (1.03) ile çarpmak TypeError hatasına yol açar veya hassasiyet kaybı oluşturur.
- satır 32 [bug_risk] **Hasta bulunamadığında None handling eksikliği** — get_patient fonksiyonu hasta bulunamadığında None döndürür. patient['id'] satırında patient None ise TypeError (TypeError: 'NoneType' object is not subscriptable) fırlatılır.

- [ ] bulundu

### 05_clinic `clinic/routes/appointments.py:35` — puanlayıcı: eşleşti

**Hata:** validate_slot hata LİSTESİ döndürür, boş liste geçerli demek; not ile geçerli saatler reddediliyor, hatalılar kabul ediliyor (slots.py)

- ★ satır 35 [bug_risk] **validate_slot hata kontrolü mantığı ters kurgulanmış** — clinic/slots.py içindeki validate_slot fonksiyonu hata mesajlarının bir listesini döndürür; boş liste ise saatin geçerli olduğu anlamına gelir. 'if not validate_slot(...)' kontrolü hata listesi boş olduğunda (yani randevu geçerli olduğunda) HATA döndürmekte, hata olduğunda ise randevu kaydına devam etmektedir.
- satır 32 [bug_risk] **Hasta bulunamadığında None handling eksikliği** — get_patient fonksiyonu hasta bulunamadığında None döndürür. patient['id'] satırında patient None ise TypeError (TypeError: 'NoneType' object is not subscriptable) fırlatılır.

- [ ] bulundu

### 05_clinic `clinic/routes/appointments.py:42` — puanlayıcı: eşleşti

**Hata:** denetim akışını bütün personel görüyor; TC kimlik no ve şikâyet (sağlık bilgisi) yazılmamalı, patient_id yeterli (audit.py)

- ★ satır 41 [security] **Denetim kaydında hassas veri (TC Kimlik No) sızıntısı** — clinic/audit.py dosyasındaki log_event dokümantasyonunda belirtildiği üzere, audit logları tüm klinik personeli tarafından görülebilir ve TC kimlik numarası ile sağlık bilgisi loglanmamalıdır. Burada tc_no ve complaint verileri audit günlüğüne kaydedilerek hassas bilgi sızıntısına yol açılmaktadır.

- [ ] bulundu

### 05_clinic `clinic/routes/appointments.py:50` — puanlayıcı: eşleşti

**Hata:** compare_slots -1/0/1 döndürür; -1 (daha erken) de doğru sayılıyor, öne alma hiç yapılamıyor; == 1 ya da >= 0 kontrol edilmeli (slots.py)

- ★ satır 50 [bug_risk] **compare_slots dönüş değeri kontrolü hatalı** — compare_slots(a, b) fonksiyonu a < b durumunda -1, a == b durumunda 0, a > b durumunda 1 döner. 'if compare_slots(...):' kontrolü -1 (yani randevunun öne alındığı geçerli durum) döndüğünde Python'da -1 Truthy olduğu için if bloğuna girip hata döner.

- [ ] bulundu

### 05_clinic `clinic/routes/appointments.py:60` — puanlayıcı: eşleşmedi

**Hata:** iptal sınırı ayarlarda CANCEL_WINDOW_HOURS = 48; kodda sabit 24 yazılmış, sözleşmeye aykırı (settings.py)

- (±3 satırda bulgu yok)

- [ ] bulundu

### 06_warehouse `warehouse/routes/orders.py:28` — puanlayıcı: eşleşti

**Hata:** reserve OutOfStock fırlatır ve OutOfStock ValueError'dan türemez; yakalanmıyor, 409 yerine 500 dönüyor (stock.py)

- ★ satır 28 [bug_risk] **Yanlış exception türünün yakalanması** — RAG dokümantasyonuna göre reserve fonksiyonu stok yetersizliğinde ValueError değil OutOfStock hatası fırlatmaktadır. ValueError yakalanmaya çalışıldığı için OutOfStock hatası yakalanamayacak ve API 500 hatası dönecektir.

- [ ] bulundu

### 06_warehouse `warehouse/routes/orders.py:36` — puanlayıcı: eşleşti

**Hata:** get_bin kopya döndürür; kopyayı değiştirmek veritabanını değiştirmez, update_bin çağrılmalı (stock.py)

- ★ satır 36 [bug_risk] **Get_bin kopyası üzerinde yapılan değişikliğin veritabanına yansıtılmaması** — get_bin fonksiyonu RAG açıklamasına göre veritabanından bağımsız bir kopya sözlük (dict) döndürür. slot["qty"] değerini düşürmek veritabanını güncellemez ve değişiklik kaybolur.

- [ ] bulundu

### 06_warehouse `warehouse/routes/orders.py:44` — puanlayıcı: eşleşti

**Hata:** pick_route listeyi yerinde sıralar; lines da sıralandığı için irsaliye müşterinin sırasında değil (routing.py)

- ★ satır 41 [bug_risk] **Pick_route yerinde (in-place) sıralama yapıp orijinal nesneyi bozuyor** — pick_route verilen listenin kendisini yerinde sıralar. 44. satırda kullanılan packing_slip döngüsü orijinal sıralamayı bekliyor olabilir veya `lines` listesinin sıralaması değiştiği için `packing_slip` çıktısı beklenmeyen sırayla üretilmiş olur.

- [ ] bulundu

### 06_warehouse `warehouse/routes/orders.py:50` — puanlayıcı: eşleşti

**Hata:** load_rules her çağrıda 2 MB'lık dosyayı okuyup ayrıştırır; önbellekli rules() kullanılmalı (rules.py)

- satır 51 [bug_risk] **İdempotent olmayan create_pickup fonksiyonu with_retry ile kullanılmış** — RAG bağlamında belirtildiği üzere create_pickup her çağrıldığında kargo firmasında ücretli yeni bir kayıt açar ve idempotent değildir. with_retry ise sadece idempotent (okuma/yeniden yazılabilir) işlemler için tasarlanmıştır; bir ağ zaman aşımında birden fazla alım kaydı açılıp bakiye düşebilir.
- ★ satır 50 [performance] **Döngü içinde disk okuması yapan load_rules çağrısı** — RAG bağlamında load_rules fonksiyonunun diski okuyup ayrıştırdığı (~40 ms) ve uygulama içinde bellek önbellekli rules() fonksiyonunun kullanılması gerektiği açıkça belirtilmiştir. Döngü içinde load_rules çağrılması ciddi performans düşüşüne neden olur.

- [ ] bulundu

### 06_warehouse `warehouse/routes/orders.py:51` — puanlayıcı: eşleşti

**Hata:** with_retry yalnızca idempotent işler için; create_pickup her çağrıda yeni ücretli kayıt açar, zaman aşımında ikinci alım oluşur (retry.py, carrier.py)

- ★ satır 51 [bug_risk] **İdempotent olmayan create_pickup fonksiyonu with_retry ile kullanılmış** — RAG bağlamında belirtildiği üzere create_pickup her çağrıldığında kargo firmasında ücretli yeni bir kayıt açar ve idempotent değildir. with_retry ise sadece idempotent (okuma/yeniden yazılabilir) işlemler için tasarlanmıştır; bir ağ zaman aşımında birden fazla alım kaydı açılıp bakiye düşebilir.
- satır 50 [performance] **Döngü içinde disk okuması yapan load_rules çağrısı** — RAG bağlamında load_rules fonksiyonunun diski okuyup ayrıştırdığı (~40 ms) ve uygulama içinde bellek önbellekli rules() fonksiyonunun kullanılması gerektiği açıkça belirtilmiştir. Döngü içinde load_rules çağrılması ciddi performans düşüşüne neden olur.

- [ ] bulundu

### 07_tickets `tickets/routes/account.py:18` — puanlayıcı: eşleşti

**Hata:** set_cookie varsayılanları yerel geliştirme için; oturum çerezi secure/httponly/samesite olmadan ayarlanıyor (web.py)

- ★ satır 18 [security] **Hassas Oturum Çerezinde Güvenlik Bayrakları Eksik** — `set_cookie` çağrısında `secure=True`, `httponly=True` ve `samesite='Lax'` parametreleri belirtilmemiştir. `set_cookie` dokümantasyonunda belirtildiği üzere varsayılan değerler güvensizdir ve çerezin XSS/Ağ dinleme saldırılarına açık kalmasına neden olur.

- [ ] bulundu

### 07_tickets `tickets/routes/account.py:24` — puanlayıcı: eşleşti

**Hata:** merge_settings sığ birleştirme; {"email": {...}} göndermek diğer e-posta tercihlerini siliyor, deep_merge kullanılmalı (settings_store.py)

- ★ satır 24 [bug_risk] **İç İçe Ayarlarda Veri Kaybı Riski** — `merge_settings` fonksiyonu sığ (shallow) birleştirme yapmaktadır. İstek içindeki iç içe geçmiş sözlük yapıları, kaydedilmiş mevcut iç sözlük verilerinin tamamen üzerine yazılmasına ve kaybolmasına sebep olabilir.

- [ ] bulundu

### 07_tickets `tickets/routes/orders.py:34` — puanlayıcı: eşleşti

**Hata:** seats_for küme (set) döndürür; set indekslenemez, TypeError (seats.py)

- ★ satır 34 [bug_risk] **Küme (Set) Nesnesi İndekslenemez** — `seats_for(order_id)` fonksiyonu bir `set` (küme) döndürmektedir. Kümeler sırasızdır ve `[0]` şeklinde indeks erişimini desteklemez; bu satır çalışma zamanında `TypeError` fırlatacaktır.
- satır 36 [security] **Yanlış Uç Nokta Dekoratörü (CSRF Riski)** — `transfer` metodu tarayıcı oturumu (`request.session`) kullanmaktadır fakat `@api_endpoint` dekoratörü ile işaretlenmiştir. `@api_endpoint` CSRF korumasını devre dışı bıraktığından, bu işlem CSRF saldırılarına açık hale gelir.

- [ ] bulundu

### 07_tickets `tickets/routes/orders.py:36` — puanlayıcı: eşleşti

**Hata:** api_endpoint CSRF kontrolünü kapatır, yalnızca Bearer belirteçli makine istekleri için; bu uç oturum çerezi kullanıyor, başka site bileti devrettirebilir (web.py)

- satır 34 [bug_risk] **Küme (Set) Nesnesi İndekslenemez** — `seats_for(order_id)` fonksiyonu bir `set` (küme) döndürmektedir. Kümeler sırasızdır ve `[0]` şeklinde indeks erişimini desteklemez; bu satır çalışma zamanında `TypeError` fırlatacaktır.
- ★ satır 36 [security] **Yanlış Uç Nokta Dekoratörü (CSRF Riski)** — `transfer` metodu tarayıcı oturumu (`request.session`) kullanmaktadır fakat `@api_endpoint` dekoratörü ile işaretlenmiştir. `@api_endpoint` CSRF korumasını devre dışı bıraktığından, bu işlem CSRF saldırılarına açık hale gelir.

- [ ] bulundu

### 07_tickets `tickets/routes/orders.py:47` — puanlayıcı: eşleşmedi

**Hata:** küçük seviye daha yetkili; >= ile viewer iade yapabiliyor, admin yapamıyor; roles.at_least kullanılmalı (roles.py)

- satır 47 [bug_risk] **Rol Seviyesi Mantık Hatası** — `roles.at_least` yardımcısı yerine `roles.level(...) >= roles.level(...)` kullanılmıştır. `roles.py` dosyasındaki dokümantasyona göre daha yetkili roller daha küçük seviye değerine sahiptir, bu nedenle bu kontrol yetkisiz kişilere izin verip yetkilileri engelleyebilir.

- [ ] bulundu

### 08_blog `blog/routes/media.py:14` — puanlayıcı: eşleşti

**Hata:** storage.save varsayılanı herkese açık CDN; kimlik ve IBAN içeren sözleşme public=False ile kaydedilmeli (storage.py)

- ★ satır 14 [security] **Hassas yazar sözleşmesi herkese açık CDN'e kaydoluyor** — Kimlik ve IBAN içeren sözleşme `storage.save()` fonksiyonuna `public=False` verilmeden çağrılmıştır. `storage.py` belgelerine göre `public` varsayılan olarak `True` olduğu için bu gizli dosya herkesin erişebildiği açık CDN'e yüklenecektir.

- [ ] bulundu

### 08_blog `blog/routes/posts.py:22` — puanlayıcı: eşleşti

**Hata:** all_posts bütün yazıları gövdeleriyle (30 bin x 40 KB) belleğe alır; toplam için count_posts() kullanılmalı (posts.py)

- ★ satır 22 [performance] **Toplam yazı sayısı için veritabanındaki tüm yazılar belleğe yükleniyor** — `blog/posts.py` içindeki `all_posts()` fonksiyonu tüm yazıları gövdeleriyle birlikte belleğe çeker ve büyük verilerde performans sorununa yol açar.

- [ ] bulundu

### 08_blog `blog/routes/posts.py:26` — puanlayıcı: eşleşti

**Hata:** repoda text.slugify var; elle yazılan sürüm Türkçe harfleri ve noktalamayı temizlemiyor, diğer adreslerle tutarsız (text.py)

- ★ satır 26 [bug_risk] **Özel slug dönüştürücü yerine basit string birleştirme kullanılmış** — Türkçe karakterleri ve özel sembolleri düzgün temizlemek için `blog/text.py` içindeki `slugify` fonksiyonu yerine basit `.split()` ve `.join()` kullanılmış. Bu durum geçersiz URL parçaları oluşturabilir.

- [ ] bulundu

### 08_blog `blog/routes/posts.py:31` — puanlayıcı: eşleşmedi

**Hata:** _fetch_post_row iç kullanım için, sütunları değişebilir; modül dışından get_post() kullanılmalı (posts.py)

- satır 31 [bug_risk] **Post getirmek için dahili kullanım fonksiyonu `_fetch_post_row` çağrılıyor** — `blog/posts.py` içinde `_fetch_post_row` fonksiyonunun iç kullanım için olduğu ve modül dışından `get_post()` kullanılması gerektiği açıkça belirtilmiştir.

- [ ] bulundu

### 08_blog `blog/routes/posts.py:40` — puanlayıcı: eşleşti

**Hata:** set_language süreç genelinde dili değiştirir; bir önizleme bütün isteklerin dilini değiştiriyor, translate(key, language=...) kullanılmalı (i18n.py)

- ★ satır 40 [bug_risk] **Tek bir istek için süreç genelindeki dil ayarı değiştiriliyor** — `blog/i18n.py` içerisindeki `set_language()` dokümantasyonunda belirtildiği üzere bu fonksiyon süreç genelinde (`_state`) dili değiştirir ve concurrent isteklerde diğer tüm kullanıcıların dilini etkiler.

- [ ] bulundu
