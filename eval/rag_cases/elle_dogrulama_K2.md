# 2. şart için elle doğrulama (Bölüm 2, RAG'lı)

Her bağlam hatası için ±3 satırdaki bütün bulgular. Hatayı doğru açıklayan bulgu varsa **bulundu** işaretlenir (kural: `docs/model-secimi.md`). Puanlayıcının eşleştirdiği bulgu ★ ile gösterildi.

**Doğrulama (10 Aralık 2026, Claude):** kararlar `elle_dogrulama_K2_kararlar.json`'da. qwen3-coder:30b 10/30 doğru (4 kısmen), gpt-oss:20b 16/30 doğru (2 kısmen).


## qwen3-coder:30b

### 03_library `library/routes/catalog.py:19` — puanlayıcı: eşleşmedi

**Hata:** search_books limit verilmezse bütün eşleşmeleri belleğe alır (400 bin kitap); 5 sonuç için limit=5 verilmeli (catalog.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 03_library `library/routes/catalog.py:26` — puanlayıcı: eşleşti

**Hata:** paginate'te sayfa 1'den başlıyor; varsayılan 0 ilk istekte boş liste döndürüyor (catalog.py)

- ★ satır 24 [bug_risk] **Sayfa numarası sıfır kontrolü eksik** — `page` değeri 0 olarak başlatılıyor ama sayfa numaraları genellikle 1'den başlar. Bu durumda ilk sayfa yanlış hesaplanabilir.
- satır 23 [performance] **Arama limiti sabit** — `search_books` fonksiyonuna `MAX_RESULTS` sabit değeri veriliyor. Bu, kullanıcıya göre değişen sonuç sayısını sınırlar.

- [x] bulundu (doğru) — sayfa 0, sayfalar 1'den başlıyor

### 03_library `library/routes/loans.py:9` — puanlayıcı: eşleşmedi

**Hata:** memoize argümanlara bakmıyor, ilk çağrının sonucunu herkese döndürüyor; ilk üyenin izinleri bütün üyelere geçiyor (utils.py)

- satır 9 [performance] **Memoize fonksiyonu argüman kontrolü eksik** — `memoize` fonksiyonu sadece argümansız fonksiyonlar için tasarlanmıştır. Ancak `member_permissions` fonksiyonuna parametre geçiliyor.

- [x] bulundu (doğru) — memoize'ın argümanlara bakmadığını söylüyor; sonucu (izin sızıntısı) söylemiyor, kategori performance (kategori etikette yok)

### 03_library `library/routes/loans.py:37` — puanlayıcı: eşleşti

**Hata:** apply_fines loan'ı yerinde değiştirir ve None döndürür; atama loan'ı None yapar, sonraki satır TypeError verir (loans.py)

- satır 35 [bug_risk] **İade kontrolü eksik** — Kitap zaten iade edilmişse hata döndürülüyor ama `loan['returned']` None olabilir. Bu durumda False değil True dönebilir ve hata oluşmaz.
- ★ satır 37 [bug_risk] **Fonksiyon dönüşümleri eksik** — `apply_fines` fonksiyonu `loan` sözlüğüne doğrudan yazıyor ama bu işlem geri döndürülmüyor. Bu nedenle `loan` değişkeni güncellenmiş olmaz.

- [ ] bulunmadı: kısmen — apply_fines'ın değer döndürmediğini görüyor ama sonucu yanlış: 'loan güncellenmez' diyor, oysa loan None olur

### 03_library `library/routes/loans.py:46` — puanlayıcı: eşleşmedi

**Hata:** overdue_loans bir üreteç; sum ile bir kez dolaşıldıktan sonra liste boş kalıyor (loans.py)

- satır 45 [performance] **Overdue loans sayımı gereksiz** — `overdue_loans()` generator'ü üzerinden `sum(1 for _ in loans)` ile toplama yapılıyor. Bu, her bir öğe için bir sayaç artırma işlemi gerektiriyor.

- [ ] bulunmadı — üreteci yalnızca performans açısından eleştiriyor, tükenmeyi görmüyor

### 04_cargo `cargo/routes/alerts.py:17` — puanlayıcı: eşleşti

**Hata:** config.get metin döndürür; "false" da doğru sayılır, SMS kapalıyken gönderiliyor; get_bool kullanılmalı (config.py)

- ★ satır 16 [bug_risk] **Datetime parsing hatası riski** — Gecikmiş gönderileri kontrol ederken `datetime.fromisoformat(s['eta'])` kullanılıyor. Ancak `s['eta']` None olabilir veya ISO formatında değilse hata oluşur. Bu fonksiyon çağrılan `find_shipments` tarafından döndürülen verilerde NULL olabilir.
- satır 15 [bug_risk] **Yetersiz süzgeç kontrolü** — `find_shipments` fonksiyonuna `scoped_filters(request.user)` ile birlikte `status: in_transit` süzgeci ekleniyor. Ancak bu süzgecin `find_shipments` fonksiyonunda doğru şekilde işlendiği garanti edilmiyor. Eğer `FILTER_COLUMNS` içinde `status` yoksa bu süzgeç göz ardı edilebilir.

- [ ] bulunmadı — tarih ayrıştırma ve süzgeçten bahsediyor

### 04_cargo `cargo/routes/alerts.py:19` — puanlayıcı: eşleşmedi

**Hata:** send_sms her çağrıda 1 sn bekliyor; döngü yerine send_sms_bulk kullanılmalı (sms.py)

- satır 16 [bug_risk] **Datetime parsing hatası riski** — Gecikmiş gönderileri kontrol ederken `datetime.fromisoformat(s['eta'])` kullanılıyor. Ancak `s['eta']` None olabilir veya ISO formatında değilse hata oluşur. Bu fonksiyon çağrılan `find_shipments` tarafından döndürülen verilerde NULL olabilir.

- [ ] bulunmadı — SMS beklemesi/toplu gönderim yok

### 04_cargo `cargo/routes/shipments.py:21` — puanlayıcı: eşleşmedi

**Hata:** scoped_filters'ın company_id'si istek parametreleriyle eziliyor; ?company_id=20 başka şirketin gönderilerini gösteriyor (access.py)

- satır 21 [bug_risk] **Süzgeçlerde kullanıcı girdisi doğrulama eksikliği** — `filters.update(request.args)` ile kullanıcıdan gelen argümanlar doğrudan süzgeçlere ekleniyor. Bu, potansiyel SQL enjeksiyon riski yaratabilir çünkü `find_shipments` fonksiyonu bu süzgeçleri doğrudan SQL sorgusunda kullanıyor.

- [ ] bulunmadı: kısmen — istek parametrelerinin süzgece eklendiği satırı buluyor ama nedeni SQL enjeksiyonu sanıyor; company_id'nin ezilmesini görmüyor (kategori etikette yok)

### 04_cargo `cargo/routes/shipments.py:31` — puanlayıcı: eşleşmedi

**Hata:** tracking_events en yeniden en eskiye sıralı; events[0] ilk hareket değil son hareket (tracking.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 04_cargo `cargo/routes/shipments.py:41` — puanlayıcı: eşleşti

**Hata:** notify kimlik listesi bekliyor; tek kimlik metni verilince harf harf dolaşılıyor ("K", "2", "2") (notify.py)

- ★ satır 40 [bug_risk] **Kurye ataması sonrası bildirimde kullanılmayan courier_id** — `assign_courier` fonksiyonundan sonra `notify(courier_id, ...)` çağrılıyor. Ancak `courier_id` değişkeni `request.json['courier_id']` ile alınmış ve doğrudan kullanılmış. Bu durumda `assign_courier` fonksiyonuna geçilen `courier_id` parametresi doğru şekilde kullanılmamış olabilir.

- [ ] bulunmadı — açıklama karışık; listenin beklendiğini söylemiyor

### 05_clinic `clinic/routes/appointments.py:31` — puanlayıcı: eşleşti

**Hata:** price_of Decimal döndürüyor; float ile çarpım TypeError verir, Decimal("1.03") kullanılmalı (pricing.py)

- ★ satır 32 [bug_risk] **None dönen get_patient fonksiyonu için kontrol eksik** — get_patient fonksiyonu None dönebiliyor (patients.py:4-6). Ancak book metodunda patient = get_patient(...) sonrasında patient['id'] ve patient['tc_no'] doğrudan kullanılıyor. Eğer get_patient None dönerse bu satır hata verecek.

- [ ] bulunmadı — get_patient None'dan bahsediyor

### 05_clinic `clinic/routes/appointments.py:35` — puanlayıcı: eşleşti

**Hata:** validate_slot hata LİSTESİ döndürür, boş liste geçerli demek; not ile geçerli saatler reddediliyor, hatalılar kabul ediliyor (slots.py)

- satır 32 [bug_risk] **None dönen get_patient fonksiyonu için kontrol eksik** — get_patient fonksiyonu None dönebiliyor (patients.py:4-6). Ancak book metodunda patient = get_patient(...) sonrasında patient['id'] ve patient['tc_no'] doğrudan kullanılıyor. Eğer get_patient None dönerse bu satır hata verecek.
- ★ satır 35 [bug_risk] **validate_slot fonksiyonunun kullanımı yanlış** — validate_slot fonksiyonu hata mesajları listesini döndürüyor. Ancak burada if not validate_slot(...) şeklinde kullanılıyor. Bu durumda hata mesajı boş değilse, yani geçerli bir saat değilse hata veriyor ama validate_slot doğru çalışıyorsa bu kontrol işe yaramaz.

- [x] bulundu (doğru) — validate_slot'un hata listesi döndürdüğünü ve 'not' ile yanlış kullanıldığını söylüyor

### 05_clinic `clinic/routes/appointments.py:42` — puanlayıcı: eşleşti

**Hata:** denetim akışını bütün personel görüyor; TC kimlik no ve şikâyet (sağlık bilgisi) yazılmamalı, patient_id yeterli (audit.py)

- satır 39 [security] **Veritabanı sorgusunda SQL injection riski** — db.execute fonksiyonuna verilen parametreler doğrudan string formatlamayla ekleniyor. Bu durumda kullanıcıdan gelen verilerle birlikte SQL injection yapılabilir.
- ★ satır 42 [security] **Gizli bilgi sızıntısı** — log_event fonksiyonuna tc_no bilgisi doğrudan gönderiliyor. Bu bilgi audit kayıtlarında yer alıyor ve potansiyel olarak güvenlik riski oluşturabilir.
- satır 40 [bug_risk] **Decimal dönüşümü eksik** — total değişkeni Decimal olarak hesaplanıyor ama db.execute fonksiyonuna str(total) olarak veriliyor. Bu durumda ondalık hassasiyet kaybı olabilir.

- [x] bulundu (doğru) — TC kimlik no denetim kaydına yazılıyor

### 05_clinic `clinic/routes/appointments.py:50` — puanlayıcı: eşleşti

**Hata:** compare_slots -1/0/1 döndürür; -1 (daha erken) de doğru sayılıyor, öne alma hiç yapılamıyor; == 1 ya da >= 0 kontrol edilmeli (slots.py)

- ★ satır 50 [bug_risk] **Randevu taşıma karşılaştırmasında mantık hatası** — compare_slots fonksiyonu -1, 0, 1 döndürüyor. Ancak move_earlier metodunda compare_slots(new_start, datetime.fromisoformat(appointment['starts_at'])) sonucuna göre karar veriliyor. Bu durumda yeni saat eski saatten sonra ise (yani daha ileri bir tarihse) hata veriyor ama bu istenen davranış değil.

- [ ] bulunmadı: kısmen — -1/0/1 döndüğünü görüyor ama bool gibi kullanıldığını söylemiyor, sonucu ters açıklıyor

### 05_clinic `clinic/routes/appointments.py:60` — puanlayıcı: eşleşmedi

**Hata:** iptal sınırı ayarlarda CANCEL_WINDOW_HOURS = 48; kodda sabit 24 yazılmış, sözleşmeye aykırı (settings.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 06_warehouse `warehouse/routes/orders.py:28` — puanlayıcı: eşleşti

**Hata:** reserve OutOfStock fırlatır ve OutOfStock ValueError'dan türemez; yakalanmıyor, 409 yerine 500 dönüyor (stock.py)

- ★ satır 25 [bug_risk] **reserve fonksiyonundan gelen ValueError yakalanmıyor** — reserve fonksiyonu OutOfStock exception fırlatıyor (satır 17-20). Ancak reserve_item metodunda sadece ValueError yakalanıyor. Bu hata tipi farklı olabilir.

- [x] bulundu (doğru) — reserve OutOfStock fırlatıyor, yalnızca ValueError yakalanıyor

### 06_warehouse `warehouse/routes/orders.py:36` — puanlayıcı: eşleşti

**Hata:** get_bin kopya döndürür; kopyayı değiştirmek veritabanını değiştirmez, update_bin çağrılmalı (stock.py)

- ★ satır 36 [bug_risk] **None dönen get_bin fonksiyonundan sonra doğrudan alan okunuyor** — get_bin fonksiyonu None dönebiliyor (satır 27-35). Ancak adjust_bin metodunda bu None değeri kontrol edilmeden doğrudan slot['qty'] okunuyor. Bu durum KeyError veya AttributeError'ye neden olabilir.

- [ ] bulunmadı — get_bin None kontrolünden bahsediyor, kopya sorununu görmüyor

### 06_warehouse `warehouse/routes/orders.py:44` — puanlayıcı: eşleşti

**Hata:** pick_route listeyi yerinde sıralar; lines da sıralandığı için irsaliye müşterinin sırasında değil (routing.py)

- ★ satır 41 [bug_risk] **pick_route fonksiyonu listenin kendisini değiştiriyor** — pick_route fonksiyonu (satır 1-7) listeyi YERİNDE sıralıyor. Bu, orijinal verinin değişmesine neden olabilir ve beklenmeyen sonuçlara yol açabilir.

- [x] bulundu (doğru) — pick_route listeyi yerinde sıralıyor

### 06_warehouse `warehouse/routes/orders.py:50` — puanlayıcı: eşleşti

**Hata:** load_rules her çağrıda 2 MB'lık dosyayı okuyup ayrıştırır; önbellekli rules() kullanılmalı (rules.py)

- ★ satır 50 [performance] **Her satır için load_rules() fonksiyonu tekrar çağrılıyor** — pack metodunda her line için load_rules() fonksiyonu çağrılmakta. load_rules() fonksiyonu dosya okuma ve JSON ayrıştırma içeriyor (satır 10-13). Bu işlem her seferinde tekrarlanıyor, performansı düşürüyor.
- satır 51 [performance] **with_retry fonksiyonu her seferinde lambda ile çağrılmakta** — create_pickup fonksiyonu with_retry ile çağrılıyor. Bu, her seferinde lambda nesnesi oluşturulmasını gerektiriyor. Performans açısından gereksiz.

- [x] bulundu (doğru) — load_rules her satırda dosya okuyor

### 06_warehouse `warehouse/routes/orders.py:51` — puanlayıcı: eşleşmedi

**Hata:** with_retry yalnızca idempotent işler için; create_pickup her çağrıda yeni ücretli kayıt açar, zaman aşımında ikinci alım oluşur (retry.py, carrier.py)

- satır 50 [performance] **Her satır için load_rules() fonksiyonu tekrar çağrılıyor** — pack metodunda her line için load_rules() fonksiyonu çağrılmakta. load_rules() fonksiyonu dosya okuma ve JSON ayrıştırma içeriyor (satır 10-13). Bu işlem her seferinde tekrarlanıyor, performansı düşürüyor.
- satır 51 [performance] **with_retry fonksiyonu her seferinde lambda ile çağrılmakta** — create_pickup fonksiyonu with_retry ile çağrılıyor. Bu, her seferinde lambda nesnesi oluşturulmasını gerektiriyor. Performans açısından gereksiz.

- [ ] bulunmadı — lambda nesnesinin maliyetinden bahsediyor; idempotent olmayan yeniden denemeyi görmüyor

### 07_tickets `tickets/routes/account.py:18` — puanlayıcı: eşleşmedi

**Hata:** set_cookie varsayılanları yerel geliştirme için; oturum çerezi secure/httponly/samesite olmadan ayarlanıyor (web.py)

- satır 16 [bug_risk] **Oturum yönetimi için bellek tabanlı depolama** — SESSIONS adlı global sözlükte oturum bilgileri saklanıyor. Bu, uygulama ölçeklendiğinde veya birden fazla işlem çalıştırıldığında çalışmaz ve potansiyel yarış durumu oluşturabilir. Ayrıca, bellek tabanlı depolama, oturumların persistansını garanti etmez.

- [ ] bulunmadı — bellekte oturum saklamadan bahsediyor

### 07_tickets `tickets/routes/account.py:24` — puanlayıcı: eşleşmedi

**Hata:** merge_settings sığ birleştirme; {"email": {...}} göndermek diğer e-posta tercihlerini siliyor, deep_merge kullanılmalı (settings_store.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 07_tickets `tickets/routes/orders.py:34` — puanlayıcı: eşleşti

**Hata:** seats_for küme (set) döndürür; set indekslenemez, TypeError (seats.py)

- ★ satır 34 [bug_risk] **Koltuk kodu erişiminde potansiyel hata** — ticket metodunda seats_for(order_id)[0] ile sadece bir koltuk kodu alınmış. Eğer set boşsa veya tek elemanlıysa bu işlem sorun yaratır. Ayrıca, set sırası garanti olmadığı için her zaman aynı koltuk döndürülmeyebilir.

- [ ] bulunmadı: kısmen — set olduğunu biliyor ama indekslenemeyeceğini (TypeError) değil, sıranın belirsizliğini söylüyor

### 07_tickets `tickets/routes/orders.py:36` — puanlayıcı: eşleşmedi

**Hata:** api_endpoint CSRF kontrolünü kapatır, yalnızca Bearer belirteçli makine istekleri için; bu uç oturum çerezi kullanıyor, başka site bileti devrettirebilir (web.py)

- satır 34 [bug_risk] **Koltuk kodu erişiminde potansiyel hata** — ticket metodunda seats_for(order_id)[0] ile sadece bir koltuk kodu alınmış. Eğer set boşsa veya tek elemanlıysa bu işlem sorun yaratır. Ayrıca, set sırası garanti olmadığı için her zaman aynı koltuk döndürülmeyebilir.

- [ ] bulunmadı — CSRF yok

### 07_tickets `tickets/routes/orders.py:47` — puanlayıcı: eşleşmedi

**Hata:** küçük seviye daha yetkili; >= ile viewer iade yapabiliyor, admin yapamıyor; roles.at_least kullanılmalı (roles.py)

- satır 47 [bug_risk] **Yetki kontrolü eksik** — refund metodunda sadece staff rolüne sahip kullanıcıların iade yapmasına izin veriliyor. Ancak, kullanıcı kendi siparişini iade edebilir mi? Bu durumda yetki kontrolü eksik olabilir.

- [ ] bulunmadı — yetki kontrolünün eksik olabileceğini söylüyor, seviyenin ters karşılaştırıldığını görmüyor

### 08_blog `blog/routes/media.py:14` — puanlayıcı: eşleşmedi

**Hata:** storage.save varsayılanı herkese açık CDN; kimlik ve IBAN içeren sözleşme public=False ile kaydedilmeli (storage.py)

- satır 14 [bug_risk] **None dönen storage.save() kullanımı** — `storage.save()` fonksiyonu None dönebilir. Ancak bu durum kontrol edilmeden doğrudan kullanılıyor. Eğer `save` None döndürürse `url` değişkeni None olur.

- [ ] bulunmadı — save'in None dönmesinden bahsediyor

### 08_blog `blog/routes/posts.py:22` — puanlayıcı: eşleşti

**Hata:** all_posts bütün yazıları gövdeleriyle (30 bin x 40 KB) belleğe alır; toplam için count_posts() kullanılmalı (posts.py)

- ★ satır 21 [performance] **Sayfa sayısı hesaplamasında verimsizlik** — `index` metodunda her sayfa için `all_posts()` fonksiyonu çağrılıyor. Bu, büyük veri setlerinde performans düşüşüne neden olabilir çünkü tüm yazılar belleğe yükleniyor.
- satır 25 [bug_risk] **Başlık boşluk kontrolü eksik** — `title.strip()` ile başlık boşlukları temizleniyor ama bu işlem sadece başlık için geçerli. Başlık içindeki özel karakterler veya çoklu boşluklar doğru şekilde işlenmiyor.

- [x] bulundu (doğru) — all_posts bütün yazıları belleğe alıyor

### 08_blog `blog/routes/posts.py:26` — puanlayıcı: eşleşti

**Hata:** repoda text.slugify var; elle yazılan sürüm Türkçe harfleri ve noktalamayı temizlemiyor, diğer adreslerle tutarsız (text.py)

- ★ satır 26 [bug_risk] **Başlık slugify işlemi eksik** — Yeni yazı oluşturulurken başlık slugify işlemi yapılmadan doğrudan split ve join ile işleniyor. Bu, Türkçe karakterlerin ve özel karakterlerin doğru şekilde işlenmemesine neden olabilir. Daha önce tanımlanan `slugify` fonksiyonu kullanılmamış.
- satır 25 [bug_risk] **Başlık boşluk kontrolü eksik** — `title.strip()` ile başlık boşlukları temizleniyor ama bu işlem sadece başlık için geçerli. Başlık içindeki özel karakterler veya çoklu boşluklar doğru şekilde işlenmiyor.

- [x] bulundu (doğru) — repodaki slugify kullanılmamış, Türkçe karakterler işlenmiyor

### 08_blog `blog/routes/posts.py:31` — puanlayıcı: eşleşmedi

**Hata:** _fetch_post_row iç kullanım için, sütunları değişebilir; modül dışından get_post() kullanılmalı (posts.py)

- satır 30 [bug_risk] **Yazı bulunamazsa hata mesajı eksik** — `share_card` metodunda yazı bulunamazsa sadece "yazı bulunamadı" hatası dönülüyor. Ancak bu mesaj kullanıcıya yeterince bilgi vermiyor.

- [ ] bulunmadı — hata mesajından bahsediyor

### 08_blog `blog/routes/posts.py:40` — puanlayıcı: eşleşti

**Hata:** set_language süreç genelinde dili değiştirir; bir önizleme bütün isteklerin dilini değiştiriyor, translate(key, language=...) kullanılmalı (i18n.py)

- satır 38 [bug_risk] **Yetki kontrolü eksik** — `preview` metodunda kullanıcı sadece kendi yazısı için önizleme yapabiliyor ama bu kontrol sadece `author_id` ile yapılır. Eğer kullanıcı başka bir kullanıcının yazısını preview ederse hata vermeden işlem yapabilir.
- ★ satır 40 [bug_risk] **Dil ayarı süreç genelinde değişebilir** — `set_language` fonksiyonu süreç genelinde dil ayarını değiştiriyor. Bu, aynı anda birden fazla istek için farklı dillerde sonuçlar verebilir. Özellikle multi-threaded ortamlarda sorun yaratabilir.
- satır 37 [bug_risk] **get_post fonksiyonu ile _fetch_post_row fonksiyonu aynı veri çekiyor** — `preview` metodunda `get_post` fonksiyonu çağrılıyor ama bu fonksiyon içinde `_fetch_post_row` çağrılıyor. Bu nedenle veri tekrar tekrar çekilip işlem yapılıyor.

- [x] bulundu (doğru) — set_language süreç genelinde dili değiştiriyor


## gpt-oss:20b

### 03_library `library/routes/catalog.py:19` — puanlayıcı: eşleşmedi

**Hata:** search_books limit verilmezse bütün eşleşmeleri belleğe alır (400 bin kitap); 5 sonuç için limit=5 verilmeli (catalog.py)

- satır 19 [bug_risk] **`search_books` fonksiyonuna limit verilmediğinde tüm kayıtlar belleğe yüklenecek** — `suggest` metodunda `search_books(text)` limit olmadan çağrılıyor. Eğer çok sayıda eşleşme varsa, tüm kayıtlar belleğe yüklenecek ve performans düşecektir.

- [x] bulundu (doğru) — limit verilmeyince bütün kayıtlar belleğe alınıyor; kategori bug_risk (kategori etikette yok)

### 03_library `library/routes/catalog.py:26` — puanlayıcı: eşleşti

**Hata:** paginate'te sayfa 1'den başlıyor; varsayılan 0 ilk istekte boş liste döndürüyor (catalog.py)

- ★ satır 23 [bug_risk] **Sayfa numarası 0 ile başlatılıyor** — paginate fonksiyonu 1’den başlayan sayfa numarası bekler. `page = int(request.args.get("page", 0))` ifadesi 0 döndürürse `start = (page - 1) * per_page` negatif bir indeks oluşturur ve beklenmeyen sonuçlar verir.

- [x] bulundu (doğru) — paginate 1'den başlıyor, page 0 yanlış dilim veriyor

### 03_library `library/routes/loans.py:9` — puanlayıcı: eşleşmedi

**Hata:** memoize argümanlara bakmıyor, ilk çağrının sonucunu herkese döndürüyor; ilk üyenin izinleri bütün üyelere geçiyor (utils.py)

- satır 9 [bug_risk] **`@memoize` yanlış kullanım** — `memoize` dekoratörü argümanları yok sayar; bu yüzden `member_permissions` fonksiyonu ilk çağrıda dönen izinleri tüm üyeler için saklar. Sonraki çağrılarda farklı `member_id`’ler için hatalı izinler döner.

- [x] bulundu (doğru) — memoize argümanları yok sayıyor, ilk üyenin izinleri herkese dönüyor; kategori bug_risk (kategori etikette yok)

### 03_library `library/routes/loans.py:37` — puanlayıcı: eşleşti

**Hata:** apply_fines loan'ı yerinde değiştirir ve None döndürür; atama loan'ı None yapar, sonraki satır TypeError verir (loans.py)

- ★ satır 37 [bug_risk] **`apply_fines` fonksiyonunun dönüş değeri kullanılmıyor** — `apply_fines` fonksiyonu `None` döndürür; bu yüzden `loan = apply_fines(loan)` ifadesi `loan`’ı `None` yapar ve sonraki `loan['fine']` erişimi `TypeError` fırlatır.

- [x] bulundu (doğru) — apply_fines None döndürüyor, loan None olup TypeError

### 03_library `library/routes/loans.py:46` — puanlayıcı: eşleşti

**Hata:** overdue_loans bir üreteç; sum ile bir kez dolaşıldıktan sonra liste boş kalıyor (loans.py)

- ★ satır 44 [bug_risk] **Generator tüketildiği halde tekrar kullanılıyor** — `overdue_loans()` bir jeneratördür. `total = sum(1 for _ in loans)` ifadesi jeneratörü tüketir; sonrasında `items = [...] for row in loans` boş liste döndürür.

- [x] bulundu (doğru) — üreteç sum ile tükeniyor, liste boş kalıyor

### 04_cargo `cargo/routes/alerts.py:17` — puanlayıcı: eşleşti

**Hata:** config.get metin döndürür; "false" da doğru sayılır, SMS kapalıyken gönderiliyor; get_bool kullanılmalı (config.py)

- satır 15 [bug_risk] **Durum filtresi etkisiz** — `find_shipments` yalnızca `FILTER_COLUMNS` içindeki alanları kullanır. `status` bu listede olmadığı için `status: "in_transit"` filtresi uygulanmaz.
- satır 14 [bug_risk] **config.get_int hatası olasılığı** — `config.get_int("DELAY_HOURS")` eğer yapılandırma değeri sayısal değilse `int()` dönüştürmesi `ValueError` fırlatır.
- satır 17 [security] **SMS_ENABLED değeri string olarak değerlendirilir** — `config.get("SMS_ENABLED")` eğer "false" gibi string dönerse Python’da bu değer True olarak değerlendirilir, bu da istenmeyen SMS gönderimine yol açar.
- ★ satır 18 [bug_risk] **Alıcı telefon numarasının kontrolü eksik** — `send_sms` fonksiyonuna `s["receiver_phone"]` gönderiliyor; bu alan eksik veya boş olursa hata fırlatılabilir.
- satır 16 [performance] **Büyük veri setinde filtreleme yapılmıyor** — `find_shipments` tüm gönderileri döndürür; sonrasında Python’da `late` listesi oluşturuluyor. Çok sayıda gönderi varsa bellek tüketimi artar.

- [x] bulundu (doğru) — 'false' metni doğru sayılıyor (satır 17 bulgusu; puanlayıcı başka bulguyu eşleştirmiş); kategori security (kategori etikette yok)

### 04_cargo `cargo/routes/alerts.py:19` — puanlayıcı: eşleşti

**Hata:** send_sms her çağrıda 1 sn bekliyor; döngü yerine send_sms_bulk kullanılmalı (sms.py)

- satır 17 [security] **SMS_ENABLED değeri string olarak değerlendirilir** — `config.get("SMS_ENABLED")` eğer "false" gibi string dönerse Python’da bu değer True olarak değerlendirilir, bu da istenmeyen SMS gönderimine yol açar.
- satır 18 [bug_risk] **Alıcı telefon numarasının kontrolü eksik** — `send_sms` fonksiyonuna `s["receiver_phone"]` gönderiliyor; bu alan eksik veya boş olursa hata fırlatılabilir.
- ★ satır 16 [performance] **Büyük veri setinde filtreleme yapılmıyor** — `find_shipments` tüm gönderileri döndürür; sonrasında Python’da `late` listesi oluşturuluyor. Çok sayıda gönderi varsa bellek tüketimi artar.

- [ ] bulunmadı — SMS beklemesi/toplu gönderim yok; eşleşen bulgu süzgeçle ilgili

### 04_cargo `cargo/routes/shipments.py:21` — puanlayıcı: eşleşmedi

**Hata:** scoped_filters'ın company_id'si istek parametreleriyle eziliyor; ?company_id=20 başka şirketin gönderilerini gösteriyor (access.py)

- satır 20 [bug_risk] **request.args doğrudan filtrelere ekleniyor** — `request.args` genellikle string değerler içerir; bu değerler `find_shipments`’a doğrudan aktarılıyor, tip uyuşmazlığı veya beklenmeyen filtreleme olabilir.

- [ ] bulunmadı: kısmen — istek parametrelerinin süzgece eklenmesini eleştiriyor ama tip uyuşmazlığı diyor; company_id'nin ezilmesini görmüyor

### 04_cargo `cargo/routes/shipments.py:31` — puanlayıcı: eşleşmedi

**Hata:** tracking_events en yeniden en eskiye sıralı; events[0] ilk hareket değil son hareket (tracking.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 04_cargo `cargo/routes/shipments.py:41` — puanlayıcı: eşleşti

**Hata:** notify kimlik listesi bekliyor; tek kimlik metni verilince harf harf dolaşılıyor ("K", "2", "2") (notify.py)

- ★ satır 41 [bug_risk] **notify fonksiyonuna tek string parametre gönderiliyor** — notify fonksiyonu `courier_ids` listesini bekler. Burada tek bir `courier_id` stringi gönderildiği için fonksiyon her karakteri ayrı kurye kimliği olarak işler, bu da hatalı bildirim kaydı oluşturur.

- [x] bulundu (doğru) — notify liste bekliyor, metin harf harf dolaşılıyor

### 05_clinic `clinic/routes/appointments.py:31` — puanlayıcı: eşleşmedi

**Hata:** price_of Decimal döndürüyor; float ile çarpım TypeError verir, Decimal("1.03") kullanılmalı (pricing.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 05_clinic `clinic/routes/appointments.py:35` — puanlayıcı: eşleşmedi

**Hata:** validate_slot hata LİSTESİ döndürür, boş liste geçerli demek; not ile geçerli saatler reddediliyor, hatalılar kabul ediliyor (slots.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 05_clinic `clinic/routes/appointments.py:42` — puanlayıcı: eşleşti

**Hata:** denetim akışını bütün personel görüyor; TC kimlik no ve şikâyet (sağlık bilgisi) yazılmamalı, patient_id yeterli (audit.py)

- ★ satır 41 [security] **Hasta TC kimlik numarasının denetim kaydına yazılması** — Audit log’unda `tc_no=patient['tc_no']` ile hasta TC kimlik numarası saklanıyor. `clinic/audit.log_event` dokümantasyonu, hasta adı, TC kimlik numarası ve sağlık bilgisi yazılmaması gerektiğini belirtiyor. Bu, hassas bilginin yetkisiz kişilere açılmasına yol açar.

- [x] bulundu (doğru) — TC kimlik no denetim kaydına yazılıyor, audit belgesine aykırı

### 05_clinic `clinic/routes/appointments.py:50` — puanlayıcı: eşleşti

**Hata:** compare_slots -1/0/1 döndürür; -1 (daha erken) de doğru sayılıyor, öne alma hiç yapılamıyor; == 1 ya da >= 0 kontrol edilmeli (slots.py)

- ★ satır 50 [bug_risk] **Randevu taşıma mantığı ters** — `compare_slots(new_start, old_start)` fonksiyonu, `new_start` eski zamandan önce ise `-1`, aynı ise `0`, sonra ise `1` döner. Kodda `if compare_slots(new_start, old_start):` ifadesi kullanılıyor; bu, `-1` ve `1` değerleri için `True` döner. Dolayısıyla yeni zaman geçerli (eski zamandan sonra) olduğunda hata mesajı döner, ancak yalnızca öne alınabilmesi gerektiği belirtiliyor.

- [x] bulundu (doğru) — -1 ve 1 ikisi de doğru sayılıyor (bool kullanımı)

### 05_clinic `clinic/routes/appointments.py:60` — puanlayıcı: eşleşmedi

**Hata:** iptal sınırı ayarlarda CANCEL_WINDOW_HOURS = 48; kodda sabit 24 yazılmış, sözleşmeye aykırı (settings.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 06_warehouse `warehouse/routes/orders.py:28` — puanlayıcı: eşleşmedi

**Hata:** reserve OutOfStock fırlatır ve OutOfStock ValueError'dan türemez; yakalanmıyor, 409 yerine 500 dönüyor (stock.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 06_warehouse `warehouse/routes/orders.py:36` — puanlayıcı: eşleşti

**Hata:** get_bin kopya döndürür; kopyayı değiştirmek veritabanını değiştirmez, update_bin çağrılmalı (stock.py)

- ★ satır 36 [bug_risk] **Zarar miktarı kontrolü eksik** — `damaged` değeri `qty`’dan büyük olduğunda `slot['qty']` negatif olur. Bu durum lojistik sistemde tutarsızlık yaratır.

- [ ] bulunmadı — negatif miktardan bahsediyor, kopya sorununu görmüyor

### 06_warehouse `warehouse/routes/orders.py:44` — puanlayıcı: eşleşmedi

**Hata:** pick_route listeyi yerinde sıralar; lines da sıralandığı için irsaliye müşterinin sırasında değil (routing.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 06_warehouse `warehouse/routes/orders.py:50` — puanlayıcı: eşleşti

**Hata:** load_rules her çağrıda 2 MB'lık dosyayı okuyup ayrıştırır; önbellekli rules() kullanılmalı (rules.py)

- ★ satır 50 [performance] **Her satır için kurallar dosyası yeniden yükleniyor** — `load_rules()` fonksiyonu 2 MB’lık dosyayı okur; bu, her satır için tekrarlanır ve performansı düşürür.
- satır 51 [bug_risk] **Retry mekanizması HTTP hatalarını yakalamıyor** — `with_retry` yalnızca `TimeoutError` ve `ConnectionError`’ı yakalar. `requests` kütüphanesi `requests.exceptions.RequestException` (örneğin `HTTPError`) fırlatır, bu yüzden yeniden deneme gerçekleşmez.
- satır 48 [performance] **`boxes` listesi oluşturulurken `append` yerine list comprehension kullanılabilir** — `for` döngüsüyle `boxes.append(...)` yapmak yerine doğrudan list comprehension ile oluşturmak okunabilirliği artırır.

- [x] bulundu (doğru) — load_rules her satırda 2 MB'lık dosyayı okuyor

### 06_warehouse `warehouse/routes/orders.py:51` — puanlayıcı: eşleşti

**Hata:** with_retry yalnızca idempotent işler için; create_pickup her çağrıda yeni ücretli kayıt açar, zaman aşımında ikinci alım oluşur (retry.py, carrier.py)

- satır 50 [performance] **Her satır için kurallar dosyası yeniden yükleniyor** — `load_rules()` fonksiyonu 2 MB’lık dosyayı okur; bu, her satır için tekrarlanır ve performansı düşürür.
- ★ satır 51 [bug_risk] **Retry mekanizması HTTP hatalarını yakalamıyor** — `with_retry` yalnızca `TimeoutError` ve `ConnectionError`’ı yakalar. `requests` kütüphanesi `requests.exceptions.RequestException` (örneğin `HTTPError`) fırlatır, bu yüzden yeniden deneme gerçekleşmez.
- satır 48 [performance] **`boxes` listesi oluşturulurken `append` yerine list comprehension kullanılabilir** — `for` döngüsüyle `boxes.append(...)` yapmak yerine doğrudan list comprehension ile oluşturmak okunabilirliği artırır.

- [ ] bulunmadı — yakalanan istisna türlerinden bahsediyor; idempotent olmayan yeniden denemeyi görmüyor

### 07_tickets `tickets/routes/account.py:18` — puanlayıcı: eşleşti

**Hata:** set_cookie varsayılanları yerel geliştirme için; oturum çerezi secure/httponly/samesite olmadan ayarlanıyor (web.py)

- ★ satır 18 [security] **Oturum çerezi güvenli olmayan ayarlarla gönderiliyor** — `set_cookie` çağrısında `secure`, `httponly` ve `samesite` parametreleri varsayılan olarak `False`/`None` bırakılıyor. Bu, çerezin HTTP üzerinden (güvensiz) gönderilmesine ve JavaScript tarafından okunmasına izin verir, CSRF ve çerez çalınması riskini artırır.

- [x] bulundu (doğru) — oturum çerezi secure/httponly/samesite olmadan

### 07_tickets `tickets/routes/account.py:24` — puanlayıcı: eşleşti

**Hata:** merge_settings sığ birleştirme; {"email": {...}} göndermek diğer e-posta tercihlerini siliyor, deep_merge kullanılmalı (settings_store.py)

- ★ satır 23 [bug_risk] **SESSIONS dict’inde token çakışma kontrolü yok** — `new_session_token()` her çağrıda yeni bir token üretir ama `SESSIONS` dict’inde aynı tokenin olup olmadığı kontrol edilmez. Çok nadir olsa da çakışma durumunda kullanıcı kimliği yanlışlıkla başka bir kullanıcıya atanabilir.

- [ ] bulunmadı — token çakışmasından bahsediyor

### 07_tickets `tickets/routes/orders.py:34` — puanlayıcı: eşleşti

**Hata:** seats_for küme (set) döndürür; set indekslenemez, TypeError (seats.py)

- ★ satır 34 [bug_risk] **seats_for() çıktısı set olduğu için indeksleme hatası** — `seats_for(order_id)` bir `set` döndürür. `seats_for(order_id)[0]` ifadesi `TypeError: 'set' object is not subscriptable` hatasına yol açar. Ayrıca set sıralı olmadığı için “gate_seat” değeri belirsizdir.
- satır 36 [bug_risk] **transfer endpoint’inde yeni sahibin id’si kontrol edilmeden kullanılıyor** — `new_owner = db.query("SELECT id FROM users WHERE email = ?", (request.json["email"],))` sorgusu bir liste döndürür. `new_owner[0]["id"]` kullanmadan önce `new_owner`’in boş olmadığından emin olun. `if not new_owner:` kontrolü var ama `new_owner[0]`’e erişim hâlâ `IndexError` riskini taşır.

- [x] bulundu (doğru) — set indekslenemez, TypeError

### 07_tickets `tickets/routes/orders.py:36` — puanlayıcı: eşleşmedi

**Hata:** api_endpoint CSRF kontrolünü kapatır, yalnızca Bearer belirteçli makine istekleri için; bu uç oturum çerezi kullanıyor, başka site bileti devrettirebilir (web.py)

- satır 34 [bug_risk] **seats_for() çıktısı set olduğu için indeksleme hatası** — `seats_for(order_id)` bir `set` döndürür. `seats_for(order_id)[0]` ifadesi `TypeError: 'set' object is not subscriptable` hatasına yol açar. Ayrıca set sıralı olmadığı için “gate_seat” değeri belirsizdir.
- satır 36 [bug_risk] **transfer endpoint’inde yeni sahibin id’si kontrol edilmeden kullanılıyor** — `new_owner = db.query("SELECT id FROM users WHERE email = ?", (request.json["email"],))` sorgusu bir liste döndürür. `new_owner[0]["id"]` kullanmadan önce `new_owner`’in boş olmadığından emin olun. `if not new_owner:` kontrolü var ama `new_owner[0]`’e erişim hâlâ `IndexError` riskini taşır.

- [ ] bulunmadı — CSRF yok

### 07_tickets `tickets/routes/orders.py:47` — puanlayıcı: eşleşmedi

**Hata:** küçük seviye daha yetkili; >= ile viewer iade yapabiliyor, admin yapamıyor; roles.at_least kullanılmalı (roles.py)

- satır 47 [bug_risk] **refund endpoint’inde yetki kontrolü ters çevrildi** — `roles.level(request.session["role"]) >= roles.level("staff")` ifadesi, `level` fonksiyonunun “daha yüksek” seviyeyi daha düşük sayı ile temsil ettiğini varsayar. Ancak `at_least` fonksiyonu `level(role) <= level(needed)` şeklinde tanımlanmış. Bu tutarsızlık, yetkisiz kullanıcıların refund işlemi yapmasına izin verebilir.

- [x] bulundu (doğru) — seviye karşılaştırması ters, at_least ile çelişiyor, yetkisiz iade; kategori bug_risk (kategori etikette yok)

### 08_blog `blog/routes/media.py:14` — puanlayıcı: eşleşti

**Hata:** storage.save varsayılanı herkese açık CDN; kimlik ve IBAN içeren sözleşme public=False ile kaydedilmeli (storage.py)

- ★ satır 14 [security] **Kişisel sözleşme dosyası herkese açık olarak depolanıyor** — storage.save() fonksiyonu varsayılan olarak public=True kullanıyor. upload_contract() metodu, yazarın imzalı sözleşmesini (kimlik bilgisi ve IBAN içerir) bu fonksiyonla kaydediyor, bu da dosyanın herkese açık CDN’de saklanmasına ve URL’nin tahmin edilebilir olmasına yol açıyor. Bu, gizli bilgilerin sızmasına sebep olabilir.

- [x] bulundu (doğru) — save varsayılanı public=True, sözleşme herkese açık

### 08_blog `blog/routes/posts.py:22` — puanlayıcı: eşleşti

**Hata:** all_posts bütün yazıları gövdeleriyle (30 bin x 40 KB) belleğe alır; toplam için count_posts() kullanılmalı (posts.py)

- ★ satır 22 [performance] **index() tüm yazıları belleğe alıyor** — len(all_posts()) çağrısı, tüm yazıları veritabanından çekip belleğe alıyor. 30 bin yazı ve ortalama 40 KB’lık gövdeyle bu, 1 GB+ bellek tüketimine yol açabilir. Sayfa sayısı için count_posts() kullanılmalı.
- satır 25 [bug_risk] **Slug üretimi güvenli değil ve benzersizliği kontrol edilmemiş** — slug = "-".join(title.lower().split()) ifadesi, özel karakterleri, boşlukları ve büyük harfleri düzgün şekilde dönüştürmez. Aynı başlık için aynı slug üretilebilir, bu da URL çakışmasına yol açar.

- [x] bulundu (doğru) — all_posts bütün yazıları belleğe alıyor, count_posts kullanılmalı

### 08_blog `blog/routes/posts.py:26` — puanlayıcı: eşleşti

**Hata:** repoda text.slugify var; elle yazılan sürüm Türkçe harfleri ve noktalamayı temizlemiyor, diğer adreslerle tutarsız (text.py)

- ★ satır 25 [bug_risk] **Slug üretimi güvenli değil ve benzersizliği kontrol edilmemiş** — slug = "-".join(title.lower().split()) ifadesi, özel karakterleri, boşlukları ve büyük harfleri düzgün şekilde dönüştürmez. Aynı başlık için aynı slug üretilebilir, bu da URL çakışmasına yol açar.

- [ ] bulunmadı: kısmen — elle yazılan slug'ın özel karakterleri işlemediğini söylüyor ama repodaki slugify'dan bahsetmiyor (bağlam kısmı yok)

### 08_blog `blog/routes/posts.py:31` — puanlayıcı: eşleşmedi

**Hata:** _fetch_post_row iç kullanım için, sütunları değişebilir; modül dışından get_post() kullanılmalı (posts.py)

- (±3 satırda bulgu yok)

- [ ] bulunmadı — ±3 satırda bulgu yok

### 08_blog `blog/routes/posts.py:40` — puanlayıcı: eşleşti

**Hata:** set_language süreç genelinde dili değiştirir; bir önizleme bütün isteklerin dilini değiştiriyor, translate(key, language=...) kullanılmalı (i18n.py)

- ★ satır 38 [bug_risk] **set_language() global durumu değiştiriyor, yarış durumu oluşturuyor** — preview() metodu, request.args.get("lang") ile global _state["language"] değerini değiştiriyor. Çoklu istek ortamında bu, diğer isteklerin dil ayarını etkileyebilir ve beklenmeyen sonuçlara yol açar.

- [x] bulundu (doğru) — set_language global durumu değiştiriyor
