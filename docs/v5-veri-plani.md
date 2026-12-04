# v5 Eğitim Verisi Planı

**Durum:** taslak, 3 Aralık 2026. Hiçbir veri indirilmedi. Veri seti seçimi: [dataset-candidates.md](dataset-candidates.md) (İP3 bölümü).

## 1. Neden v5

v4 ölçümleri (tek çalıştırma, 2 demo = 14 hata, 10'u bağlam hatası):

| Ölçüm | Sonuç |
|---|---|
| Eğitimdeki türler, 16 doğrulama örneği (şemalı) | bağlam hatası v2 2/16, v4 11/16 (elle doğru: 8) |
| Demolar, RAG'lı, şemasız | 4/14, bağlam 1/10 |
| Demolar, fonksiyon fonksiyon, RAG'lı, şemasız | 5/14, bağlam 1/10 |
| Doğrulama kaybı | 0,009 (aynı şablonlardan üretildi, genellemeyi ölçmez) |

**Tahmin:** v4 bağlam hatalarını 13 kalıptan öğrendi ve yeni türlere taşıyamadı. Kanıtlanmış değil; modelin boyutu (7B) da sınır olabilir.

## 2. Cevap biçimi (düzeltildi, 3 Aralık)

**Sonuç:** `app/llm.py`'de `OLLAMA_FORMAT` (auto/schema/json) var. İP2 seti yeniden ölçüldü (10 PR, 33 hata, tek çalıştırma):

| Model | Biçim | TP / FP / FN | F1 | Görülen / görülmeyen recall |
|---|---|---|---|---|
| C2 (v2) | schema (İP2'deki) | 14 / 0 / 19 | 0,596 | 0,56 / 0,27 |
| C2 (v2) | json | 13 / 2 / 20 | 0,542 | 0,61 / 0,13 |
| v4 | schema | 10 / 2 / 23 | 0,444 | 0,39 / 0,20 |
| v4 | json | 12 / 4 / 21 | 0,490 | 0,50 / 0,20 |

Fark 1–4 hata, yani gürültü sınırında. Biçim, v4'ün zayıflığını açıklamıyor. İP2'de gösterilen C2 sayısı anlamlı ölçüde değişmedi.
v4 bağlamsız incelemede v2'yi geçmedi. v5'in tabanı C2: 0,596 (schema) ve 0,542 (json).

### İlk gerekçe (ölçümden önce yazıldı)

Ollama'ya gönderilen JSON şeması alanları alfabetik sıraya zorluyor, eğitimde sıra farklıydı. Bu düzelmeden v5 de yanlış
ölçülür. İki iş:
1. `app/llm.py`: ince ayarlı modellerde şema yerine `format: "json"`, doğrulama yine `ReviewResult` ile (onay bekliyor).
2. İP2 test setini v2 ve v4 ile yeni biçimde yeniden ölçmek (yaklaşık 40 dk). v5'in karşılaştırılacağı taban bu olacak.

## 3. Veri kaynakları

| Kaynak | Rol | Boyut (indirme) | Lisans |
|---|---|---|---|
| SWE-smith-py | gerçek repoya otomatik eklenmiş hata. 3 kayda bakıldı (3 Aralık): `patch` üçünde de hatayı **ekleyen** diff | 221 MB, 11 parça (pilot: 16,9 MB'lık bir parça) | MIT |
| SWE-rebench | gerçek issue ve düzeltme yaması | 245 MB (pilot: 33,9 MB'lık `filtered` dosyası) | CC-BY-4.0; ayrıca her kayıtta repo lisansı |
| CVEfixes | gerçek güvenlik açıkları | 1.220 MB; ancak pilottan sonra | Apache-2.0 (kartta) |
| PyPiBugs | tek satırlık mantık hataları | 3 MB | "other", doğrulanmadan kullanılmaz |
| Kendi şablonlarımız | bağlam hataları, kesin etiket | – | – |

`github-codereview` v5'e alınmıyor: yorumlar gürültülü, lisansı belirsiz. PyVul yedekte.

**Ek indirme:** RAG bağlamı için her reponun `base` hali gerekir. Boyutu bilinmiyor, pilotta ölçülecek.
Repo lisansı MIT, BSD veya Apache olmayan kayıtlar atılır. 53 test reposu tamamen dışlanır.

### Pilot indirmesi (3 Aralık)

`training/data_v5_raw/` (gitignore'da), iki dosyanın SHA-256 değeri doğrulandı. Süzgeçten sonra kalan kayıt:

| Süzgeç | SWE-rebench (filtered) | SWE-smith-py (parça 0) |
|---|---|---|
| Başlangıç | 6542 (1790 repo) | 4628 (12 repo) |
| 53 test reposu çıkınca | 6290 | 4628 |
| Adı test reposuyla aynı olanlar da çıkınca | 6211 (`iterative/dvc` 72, `altair-viz/altair` 4, `alanmcruickshank/sqlfluff` 3) | 4628 |
| Lisans MIT/BSD/Apache | 6035 | kayıtta alan yok |
| Patch ve açıklama dolu | 6035 | 3698 |
| 1–3 kaynak .py, en çok 40 değişen satır | **4366 (1407 repo)** | **3178 (12 repo)** |

- **SWE-smith'te repo lisansı ayrıca bakılmalı:** `cog-creators/red-discordbot` GPL-3.0, pilottan çıkarıldı. Veri setinin MIT etiketi depolardaki kodu kapsamaz.
- Pilot örneği `pilot_sample.jsonl`: 25 SWE-rebench (25 repo) + 25 SWE-smith (11 repo), tohum 42. GPL ve 5 GB'lık `roboflow/supervision` kayıtları
  tohum 43 ile değiştirildi. Seçim kayıtların içeriğine bakılmadan yapıldı.
- Depo arşivleri: 36 arşiv, 76 MB (`repos/`, diske açılmadı). 50 yamanın 50'si arşivdeki dosyayla birebir uyuyor. Belirsiz lisanslar LICENSE
  dosyasından okundu, hepsi MIT, BSD ya da Apache.
- SWE-smith'te 11–12 repo az: tam veride bütün parçalar gerekir, repo başına üst sınır konmalı (tek parçada pygments 990 kayıt).

## 4. Kaydın eğitim örneğine dönüşmesi

1. **PR'ı kur.** SWE-smith: yamanın doğrudan kendisi kullanılmaz; silinen satırda doğru kod göründüğü için cevap ele verilir. Değişen fonksiyon base'den çıkarılır,
   head'de **hatalı** haliyle eklenir. SWE-rebench aynı biçimde: düzeltmenin değiştirdiği
   fonksiyonlar base'den çıkarılır, head'de **hatalı** haliyle eklenir. Düz ters yama kullanılmaz: kontrolün silindiği
   yapay PR'lar üretir, model "silinen satır"a bakmayı öğrenir.
2. **Satır etiketi.** Düzeltmenin değiştirdiği satırlar. Düzeltme yalnızca satır ekliyorsa etiket en yakın hatalı satıra konur; belirsizse kayıt atılır.
3. **Bağlam.** Botun kendi kodu: `index_files` + `retrieve`. v4'teki gibi, hatayı anlamak için gereken kod getirilmediyse
   etiket kaldırılır.
4. **Açıklama.** Kategori, önem, Türkçe başlık, açıklama ve öneriyi öğretmen model yazar. Girdi: issue, hatalı kod, düzeltme, bağlam.
   Satır ve dosya öğretmenden alınmaz, yamadan gelir.
5. **Karşıt çift.** Aynı fonksiyonun düzeltilmiş hali "sorun yok" örneği olur. Model farkı öğrenir, her değişikliğe bulgu yazmaz.
6. **Ayıklama.** Yeni özellik istekleri, yalnızca test/doküman değişikliği, 3'ten fazla dosya, 5000 tokenı aşan prompt, tekrarlar.

**Öğretmen model (açık karar):** Gemini'nin kullanım şartlarında çıktılarla model eğitmeye dair kısıt olup olmadığı **kontrol
edilmeden kullanılmayacak**. Kısıt varsa Kaggle'da çalışan, lisansı uygun açık ağırlıklı bir model. Öğretmenin metni elle örneklenip denetlenir.

### Dönüştürme sonucu (3 Aralık, `training/real_data.py`)

- 50 kaydın **38'i** çevrildi: SWE-rebench 16/25, SWE-smith 22/25. Atılanlar: 7 dağınık değişiklik, 4 fonksiyon dışında değişiklik, 1 uzun fonksiyon.
  38 kaydın hepsinin düzeltilmiş ikizi var.
- Süre: 11.032 embedding, 75,2 dk (yaklaşık 2,4 parça/sn). Önbellekten yeniden üretim 0,3 dk. En büyük repo (pygments) tek başına 24 dk.
- **Kayıtlar görüldükten sonra iki etiket kusuru düzeltildi:** anlamı aynı kalan değişiklik (`1+x` / `x+1`) ve taşınan kodun iki hata
  sayılması. 4 kayıtta birer fazla etiket silindi (58 → 54). Bu 38 kayıt artık betiğin geliştirme örneğidir; bağımsız kontrol
  için betik değişmeden, görülmemiş kayıt gerekir.
- **Ön okuma (Claude; elle inceleme değil):** SWE-rebench'te 16 kaydın en az 5'i PR'dan görülebilecek bir hata değil: özellik isteği,
  davranış tercihi ya da dış kütüphanenin yeni sürümü. 4. bölümün 6. maddesindeki "özellik isteklerini ayıkla" adımı betikte henüz yok.
- **Bağlam ölçüsü zayıf:** düzeltilen satırlarda çağrılan ve repoda tanımlı isimlerin 15/15'i getirildi, ama böyle isim 38 kaydın yalnızca
  12'sinde var ve bir kısmı (`call`, `start`, `end`) ad çakışması. Bu sayı bağlam kapısının geçildiğini göstermez.
- Kayıtların çoğunda hata, fonksiyonun içinden anlaşılıyor gibi görünüyor. Doğruysa gerçek veri hata çeşitliliğini artırır, bağlam
  gerektiren hataları ise şablonlar öğretmek zorunda kalır. Elle incelemede kontrol edilecek.
- **Kapı:** "50 kayıttan en az 40" bu örnekle tutturulamaz, çünkü en fazla 38 kayıt var. Şart kaynak başına %80 olarak değiştirildi (8. bölüm).

### Kullanım şartları (3 Aralık'ta okundu; hukuki görüş değildir)

| Kaynak | Yazan | Bizim için anlamı |
|---|---|---|
| Gemini API ek şartları (23 Mart 2026), aistudio.google.com/docs/terms | Servisle, onunla rekabet eden model geliştirmek yasak; modeli kopyalamaya çalışmak da yasak | Dar bir PR inceleme modelinin "rekabet" sayılıp sayılmadığı açık değil |
| Google API şartları, 5e, developers.google.com/terms | İçerik sahibi ya da yasa izin vermedikçe dönen içerikten veritabanı kurmak, kalıcı kopya ve türev üretmek yasak | Gemini'nin ürettiği metinde nasıl uygulanacağı açık değil |
| Anthropic tüketici şartları (8 Ekim 2025), anthropic.com/legal/consumer-terms | Rekabet eden ürün geliştirmek yasak; model geliştirmek ve eğitmek bu maddede örnek olarak sayılıyor | Claude'un yazdığı eğitim metinleri için aynı soru var |

- **Öneri:** öğretmen Gemini ya da Claude olmasın. Adaylar (Hugging Face etiketine göre Apache-2.0, erişim onayı istemiyor):
  `mistralai/Mistral-Small-3.2-24B-Instruct-2506` (Türkçe, model kartındaki diller arasında), `Qwen/Qwen3-30B-A3B-Instruct-2507`.
  Kaggle'a sığıp sığmadıkları ve Türkçe açıklama kaliteleri denenmedi.
- Gemini'yi karşılaştırma modeli olarak ölçmek ayrı bir kullanımdır: çıktısı eğitime girmiyor. `training/` içinde Gemini çağrısı yok.
- **Açık sorun, önceki sürümler:** v4 bağlam kalıplarını Claude yazdı; önceki hata şablonlarında da Claude'un payı var. Danışmana
  söylenecek ve raporda belirtilecek. Takvimdeki "bağlam kalıplarını 40'a çıkarma (Claude)" adımı bu karar verilene kadar başlamayacak.

## 5. Karışım (hedef ~3500 örnek, pilottan sonra güncellenir)

| Parça | Adet | Not |
|---|---|---|
| Gerçek repo hataları (RAG'lı) | 1200 | SWE-smith ~500, SWE-rebench ~500, güvenlik ~200 |
| Bunların düzeltilmiş halleri ve diğer temiz PR'lar | 900 | toplamın ~%25'i |
| Bağlam şablonları | 900 | 13 kalıp → en az 40 kalıp |
| v2 biçiminde bağlamsız | 500 | RAG kapalı mod kötüleşmesin |

En az %20'si uzun ve çok dosyalı olmalı (3000–5000 token). v4'te en uzun örnek 2347 tokendı, otel demosunun RAG'lı promptu 3472.

## 6. Sızıntı kuralları ve doğrulama seti

- **Repo:** 53 test reposu eğitimde yok. **Ad karşılaştırması yetmiyor:** SWE-smith'te `iterative/dvc` var, SWE-PRBench'teki `treeverse/dvc`
  ile aynı proje (ad değişmiş). Dışlama yalnızca `sahip/repo` ile değil, repo adının kendisiyle de yapılacak, şüpheli eşleşmeler elle
  bakılacak. Bu yüzden `dataset-candidates.md`'deki çakışma sayıları alt sınırdır. Doğrulama repoları da eğitimden ayrı (repo bazında bölme).
- **Yeni test seti (4 Aralık 2026, `docs/yeni-test-seti-plani.md`):** Bölüm 1'in 4 deposu (`pudo/dataset`, `oauthlib/oauthlib`,
  `dandi/dandi-cli`, `flyingcircusio/batou`) ve Bölüm 3'ün 15 deposu (`eval/real_cases/testset_real.json`, ayrıca atılan
  `typesafehub/conductr-cli`) eğitimde yok. Bölüm 2'nin (`eval/rag_cases/03-08`) bağlam hatası türleri yeni şablonlara konmaz.
- **Şablon:** iki demonun bağlam türleri ve `eval/cases`'teki 15 "görülmeyen tür" yeni şablonlara konmaz. Tek istisna zaten biliniyor:
  saat dilimi hatasının tek fonksiyonluk hali v2'den beri var.
- **Gerçek veri:** bu türler gerçek kayıtlarda da çıkabilir (ör. None kontrolü, eksik yetki). Öğretmen her kaydı bu listeye göre de etiketler,
  eşleşenler atılır. Ayıklama kusursuz olmaz, raporda sınırlılık olarak yazılır.
- **Doğrulama seti (200 örnek):** 100'ü görülmeyen repolardan, 100'ü eğitime konmayan yeni bağlam kalıplarından. Kayıp dışında
  üretilen cevabın doğruluğu da (satır + kategori + elle açıklama) ölçülür.

## 7. Eğitim

- v4'teki ayarlar (QLoRA r=16, öğrenme oranı 1e-4), tek değişken veri olsun. Packing bilinçli seçilip yazılacak (v4'te habersiz açıktı).
- Ara kayıt açılacak: doğrulama ölçümüne göre en iyi adım seçilir, son adım şart değil.
- **Süre (kaba tahmin):** v4'te yaklaşık 3,7 milyon token 150 dakika sürdü. v5 ortalama 2200 tokenla ~7,7 milyon token, yani ~5 saat.
  Kaggle oturum ve haftalık GPU sınırı başlamadan kontrol edilecek.

## 8. Kapılar (sonuç görülmeden yazıldı)

| Aşama | Devam şartı | Olmazsa |
|---|---|---|
| **Pilot, 50 kayıt** (25 SWE-smith, 25 SWE-rebench) | elle kontrolde en az 40'ında satır ve açıklama doğru | o kaynak çıkarılır, filtre değişir ya da yalnızca şablon artırılır |
| Pilot: bağlam | kayıtların en az yarısında gerekli kod getiriliyor; embedding süresi kabul edilebilir | yalnızca ilgili paket indekslenir, ölçülür |
| **v5 ölçümü** | demolarda RAG'lı bağlam hatası en az 4/10 ve RAG'lı yanlış alarm en fazla 2 (açıklaması elle doğrulanmış); İP2 setinde F1 v2'nin altına düşmez | v5 ana model olmaz, sonuç raporda yazılır |
| Belgedeki hedef | RAG'lı – RAG'sız F1 farkı en az 10 puan | ulaşılamadıysa öyle raporlanır |

**Pilot kapısında değişiklik (3 Aralık, kullanıcı onayıyla, elle incelemeden önce):** 50 kayıttan 38'i çevrilebildiği için ilk satırdaki
"50'de en az 40" şartı yerine **her kaynak için ayrı ayrı en az %80 "Doğru"** aranır: SWE-rebench 16 kayıtta en az 13, SWE-smith 22 kayıtta en az 18.
- "Emin değilim" ve "anlaşılamaz" kararları doğru sayılmaz.
- Geçemeyen kaynak için tablodaki "Olmazsa" sütunu geçerlidir.
- Geçen kaynak, betik değişmeden, daha önce görülmemiş kayıtlarla bir kez daha kontrol edilir (SWE-smith için aynı 11 repo, yeni indirme yok).
- Açıklama doğruluğu bu incelemede ölçülmez, çünkü açıklamalar henüz yazılmadı; öğretmen model seçilince aynı %80 ile ayrıca bakılır.
- Sınırlılık: bu değişiklik, kayıt sayısı ve Claude'un ön okuması bilinirken yapıldı. Çevrilemeyen 12 kayıt paydaya girmiyor. Raporda belirtilecek.

Demolar küçük. Asıl ölçüm için SWE-PRBench'ten önceden seçilmiş 30 Python PR'ı (rastgele, tohum 42) RAG'sız ve RAG'lı çalıştırılacak.
Açıklama doğruluğu elle işaretlenir: satır ve kategori eşleşmesi C2'nin anlamsız bulgularını doğru saymıştı.

## 9. İş sırası ve süre (kaba tahmin, yarım gün hata payıyla)

| # | İş | Süre | Kim |
|---|---|---|---|
| 0 | Cevap biçimi düzeltmesi ve İP2 yeniden ölçümü | yarım gün | Claude, onayla |
| 1 | Pilot: indirme, dönüştürme betiği, 50 kaydı elle inceleme | 1–1,5 gün | birlikte |
| 2 | Öğretmen model kararı ve etiketleme betiği | yarım gün | birlikte |
| 3 | Bağlam kalıplarını 40'a çıkarma | 1–1,5 gün | Claude |
| 4 | Tam veri üretimi ve denetimi | 1 gün (çoğu bekleme) | Claude |
| 5 | Kaggle eğitimi | 1 gün | sen |
| 6 | Ölçüm ve rapor | 1 gün | birlikte |

Toplam **yaklaşık 6–7 iş günü**. Teslim **22 Aralık 2026 Salı** (İP2 sunumundan 3 hafta sonra).

**Takvim (öneri):**

| Tarih | İş | Çıkış noktası |
|---|---|---|
| 3–4 Aralık | 0. adım (cevap biçimi, İP2 ölçümü), canlı bot RAG testi, pilotun indirilmesi | |
| 5–8 Aralık | Pilot: 50 kayıt, öğretmen model kararı | **8 Aralık: pilot geçmezse v5 yalnızca şablon artırmayla yapılır** |
| 9–11 Aralık | Bağlam kalıpları, dönüştürme, tam üretim (gece) | |
| 12–13 Aralık | Kaggle eğitimi | |
| 14–15 Aralık | v5 ölçümü | **15 Aralık: model dondurulur. v5 şartları tutmazsa en iyi eldeki modelle devam** |
| 14–18 Aralık | 4 yapılandırmalı deney (Y1–Y4), gerçek PR testi | |
| 17–21 Aralık | Rapor, sunum provası, hata payı | |
| 22 Aralık | Teslim | |

CVEfixes (1,2 GB) bu takvime sığmaz, ancak pilot hızlı biterse eklenir. Güvenlik örnekleri SWE-smith ve şablonlardan gelir.
Web paneli ve AWS bu takvimde yok (bkz. 10. bölüm).

## 10. Açık kararlar

1. Web paneli ve AWS kurulumu belgede İP3 maddesi (README). v5 ile birlikte 22 Aralık'a yetişmeyebilir. Danışmana sorulacak: ikisi de gerekli mi?
   v5 belgede yok. Seçim yapmak gerekirse öncelik RAG'ın canlı çalışması ve 4 yapılandırmalı deney.
2. Pilot indirmesi onayı: 33,9 + 16,9 MB (veri dosyaları) ve ~20–30 repo arşivi (toplam boyut ölçülecek, sınır 500 MB).
3. Öğretmen model (şartlar okundu, 4. bölümün sonunda; öneri: Apache-2.0 açık model) ve Claude'un yazdığı şablonların durumu.
4. Gerçek veride "görülmeyen tür" ayıklaması yeterli mi, yoksa demolar artık "görülmeyen" sayılmasın mı?
