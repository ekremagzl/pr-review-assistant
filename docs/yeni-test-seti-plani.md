# Yeni test seti planı (4 Aralık 2026)

**Amaç:** İki finalist (`qwen3-coder:30b`, `gpt-oss:20b`) arasında kararı daha büyük, görülmemiş bir sette vermek (kural: `docs/model-secimi.md`,
"Kural değişikliği"). Aynı set daha sonra dört yapılandırmalı deneyde (`docs/architecture.md` §8) de kullanılacak.

**Değişmez kurallar:**
- Etiketler model çalıştırılmadan yazılır, sonuç görüldükten sonra değiştirilmez. Hatalı etiket bulunursa düzeltilmez, raporda not edilir.
- Eski setlerdeki (İP2 `eval/cases`, RAG demoları 01-02) kod ve bağlam hatası türleri tekrar kullanılmaz.
- Bağlam hatası türleri v4 şablonlarından (`training/context_templates.py`) farklı olur. Bu türler sonradan eğitim verisine konmaz.
- Arşivlerdeki depo kodu yalnızca metin olarak okunur. Kurulmaz, çalıştırılmaz.

## Bölümler

| Bölüm | Ne ölçer | Boyut (hedef) | Kod nereden | Kural şartı |
|---|---|---|---|---|
| 1. Diff'ten görülen hatalar | Tek dosyaya bakarak bulunabilen hatalar | 20 PR, ~50 hata, 4'ü hatasız PR | Gerçek açık kaynak depolar (pilot arşivlerinden 4 depo), hatalar bilerek eklenir | 1 (F1, RAG'sız) |
| 2. Bağlam hataları | RAG'ın etkisi | 6 vaka, ~42 hata (30 bağlam, 12 doğrudan) | Demolar gibi küçük çok dosyalı depolar, bu proje için yazılır | 2 ve 3 (RAG'lı) |
| 3. Gerçek hatalar | Gerçek hayattaki zorluk | 15-20 PR | SWE-rebench pilotundaki gerçek hata düzeltmeleri | Yok (yalnızca rapor) |

### Bölüm 1: diff'ten görülen hatalar
- Pilot arşivlerinden (36 depo, hepsi MIT, BSD ya da Apache) orta büyüklükte, bakımı iyi 4 depo seçilir. Her PR gerçek bir dosyada gerçekçi bir değişiklik yapar,
  içine 2-3 hata eklenir. Dört kategori de olur (hata riski, güvenlik, performans, okunabilirlik).
- İP2 setindeki 33 hatadan farklı en az 15 hata türü.
- Gerçek depo kodu olduğu için RAG'lı ölçüm de yapılabilir (dörtlü deneyde lazım).
- Biçim İP2 setiyle aynı: `before`/`after`, `# BUG(kategori)` işaretleri, `build_testset.py` ile diff ve `testset.json`.

### Bölüm 2: bağlam hataları
- 6 küçük depo (her biri 5-8 dosya), her vakada 7 hata: 5'i başka dosyaya bakmadan anlaşılmaz, 2'si diff'ten görülür.
- Farklı alanlar: ör. kütüphane ödünç sistemi, kargo takibi, randevu, envanter, yetkili API, raporlama.
- Her hata kod çalıştırılarak doğrulanır (bu kodu biz yazıyoruz, çalıştırmak güvenli).
- RAG'sız ve RAG'lı ölçülür; RAG bağlamı Kaggle'da botun kendi koduyla üretilir.
- Bağlam hatası türleri kontrol listesiyle seçilir: v4 şablonları (birim/kuruş, milisaniye, None yerine istisna, sayfa demeti, bytes,
  paylaşılan liste, kaçışsız HTML, bağlantı iadesi, toplu sorgu, limit/toplam, para birimi, doğrulama) ve demolar 01-02'deki türler hariç.

### Bölüm 3: gerçek hatalar
- SWE-rebench pilot örneğindeki 25 kayıttan (gerçek issue ve düzeltme) etiketi net olanlar alınır. PR, `v5-veri-plani.md` §4'teki gibi kurulur:
  düzeltmenin değiştirdiği fonksiyon head'de hatalı haliyle eklenir. Etiket: düzeltmenin değiştirdiği satırlar. Belirsizse kayıt atılır.
- **Değişiklik (4 Aralık, yapılırken):** Pilotun 16 rebench kaydından yalnızca 4'ü koddan görülebilir hataydı. Kalanlar özellik isteği ya da
  alan bilgisi isteyen davranış değişikliğiydi. Bu yüzden yerel SWE-rebench dosyasından tohumla yeni adaylar seçildi ve elle okundu
  (`eval/real_cases/README.md`).
- Seçimde kullanılmaz. Seçimden etkilenmeyen sayı budur.
- Bu kayıtlar ve Bölüm 1'deki depolar v5 eğitim verisinden kalıcı olarak çıkarılır.

## Puanlama
- `score.py` (satır ±3, aynı kategori, bire bir) değişmez.
- Bölüm 2'deki bağlam hataları elle doğrulanır: ±3 satırdaki bütün bulgular okunur (kural belgesindeki gibi).
- Ek olarak kategoriye bakmadan eşleşme de raporlanır (eski ölçümde doğru satırda yanlış kategoriyle yazılmış çok bulgu vardı).

## Çalıştırma
- Kaggle'da tek defter (`eval/kaggle_bench.py export` genişletilir): 2 finalist, Bölüm 1 RAG'sız, Bölüm 2 RAG'sız ve RAG'lı, Bölüm 3 RAG'lı.
  Tahmini süre: modeller indikten sonra 1 saatten az.
- **Yapılan (10 Aralık):** eski defter yerinde bırakıldı (eski ölçüm yeniden üretilebilsin), yeni defter `eval/kaggle_newset.py`:
  62 istem (Bölüm 1: 20; Bölüm 2: 6×2; Bölüm 3: 15×2, RAG'sız da eklendi, ucuz ve rapora yarar). RAG bağlamı Kaggle'da botun
  kendi koduyla (`app/rag`, deftere gömülür) ve aynı ayarlarla (nomic-embed-text, 2000 token) üretilir. Bölüm 3 depoları Kaggle'da aynı commit'ten
  indirilir; Kaggle'ın 1 MB defter sınırı yüzünden PR dosyaları deftere konmaz, arşivden ve diff'ten yeniden kurulur. Kurulan dosyaların
  (base ve head) sha256 özeti bilgisayardakiyle karşılaştırılır. Model ayarları eski ölçümle aynı (temperature 0, seed 42,
  4096 token). Bilgisayarda sahte sunucuyla uçtan uca denendi.

  ```
  python eval/kaggle_newset.py export                         # -> eval/kaggle_newset.ipynb
  # Kaggle: defteri yükle, GPU T4 x2 + Internet On, Save & Run All, Output'tan kaggle_yeni_sonuc.json indir
  python eval/kaggle_newset.py import kaggle_yeni_sonuc.json  # tablo + eval/rag_cases/elle_dogrulama_K2.md
  ```
- Gemini ve C2 bu sette dörtlü deney için ayrıca ölçülür. Model kararı için gerekmez.

## Bağımsız kontrol
Setin tamamını aynı kişi (Claude) yazıyor. Kullanıcı, model çalıştırılmadan önce rastgele 10 etiketi kontrol eder. İsterse Bölüm 2'ye kendi yazdığı bir vaka ekler.

**Sonuç (10 Aralık 2026, model çalıştırılmadan):** Kullanıcı Bölüm 2'den tohum 42 ile seçilen 10 etiketi (7'si bağlam hatası) okudu.
Hatalı etiket bulmadı (10/10). Kontrol sayfası: `eval/rag_cases/etiket-kontrolu.md`. Bölüm 1 ve 3'ten etiket kontrol edilmedi; Bölüm 2'ye
kullanıcı vakası eklenmedi. Sınırlılık: kontrol eden proje ekibinden, 10 etiket setin küçük bir kısmı (Bölüm 2'nin 42 etiketinden 10'u).

## Takvim
| Gün | İş |
|---|---|
| 4-5 Aralık | Bölüm 2 (6 vaka, kod çalıştırılarak doğrulama). **Bitti, 4 Aralık:** 42/42 hata doğrulandı (`eval/rag_cases/03-08`) |
| 6-7 Aralık | Bölüm 1 (20 PR) ve Bölüm 3 (15-20 kayıt), kullanıcının etiket kontrolü. **Bölüm 1 bitti, 4 Aralık:** 20 PR, 42 hata, 4 hatasız (`eval/cases_v2`); hedef ~50'ydi. **Bölüm 3 bitti, 4 Aralık:** 15 PR, 17 gerçek hata (`eval/real_cases`). Kullanıcının etiket kontrolü 10 Aralık'ta bitti (10/10) |
| 8 Aralık | Kaggle defteri, kullanıcı çalıştırır. **Kaydı:** defter 10 Aralık'ta hazırlandı |
| 9 Aralık | Elle doğrulama ve model kararı (planda 6 Aralık'tı). **Bitti, 10 Aralık:** Kaggle aynı gün çalıştı; kurala göre `gpt-oss:20b` (`docs/model-secimi.md`). Plandan 1 gün geç |

## Bölüm 2: seçilen hata türleri (vakalar yazılmadan, 4 Aralık)

Her vaka 5 bağlam hatası (B) + 2 doğrudan hata (D). Türlerin hiçbiri v4 şablonlarında, İP2 setinde ya da demolar 01-02'de yok.

| Vaka | Hata | Tür | Kategori |
|---|---|---|---|
| 03 kütüphane | B | Üreteç (generator) iki kez dolaşılıyor, ikincisi boş | bug_risk |
| | B | Yerinde değiştiren, None döndüren fonksiyonun sonucu atanıyor | bug_risk |
| | B | 1'den başlayan sayfa numarasına 0 veriliyor | bug_risk |
| | B | Argümanlara bakmayan önbellek dekoratörü kişiye özel veride | security |
| | B | limit verilmeyen arama bütün kataloğu yüklüyor, sonra ilk 5 alınıyor | performance |
| | D | `range(len(x) - 1)` son öğeyi atlıyor | bug_risk |
| | D | Yerleşik adı (`list`) gölgeleyen değişken | readability |
| 04 kargo | B | En yeniden eskiye sıralı listede `[0]` ilk kayıt sanılıyor | bug_risk |
| | B | Ayar değeri metin ("false"), doğruluk kontrolü hep doğru | bug_risk |
| | B | Liste bekleyen fonksiyona tek kimlik (metin) veriliyor | bug_risk |
| | B | Şirket süzgeci istek parametreleriyle eziliyor (kiracı yalıtımı) | security |
| | B | Her çağrıda 1 sn bekleyen SMS fonksiyonu döngüde, toplu sürümü var | performance |
| | D | `verify=False` ile TLS doğrulaması kapalı | security |
| | D | Kopyala-yapıştır: yanlış değişken kullanılıyor | bug_risk |
| 05 klinik | B | Decimal ile float toplanıyor (TypeError) | bug_risk |
| | B | Hata listesi döndüren doğrulayıcı "geçerli mi" diye kullanılıyor | bug_risk |
| | B | -1/0/1 döndüren karşılaştırma bool gibi kullanılıyor | bug_risk |
| | B | Bütün personelin gördüğü denetim kaydına hasta bilgisi yazılıyor | security |
| | B | Ayarlarda olan süre sabit olarak (ve farklı değerle) yazılıyor | readability, bug_risk |
| | D | Zincirleme karşılaştırma yanlış (`0 < x > 10`) | bug_risk |
| | D | Gizli değer `==` ile karşılaştırılıyor (zamanlama saldırısı) | security |
| 06 depo | B | Fırlatılan özel istisna yerine ValueError yakalanıyor | bug_risk |
| | B | Kopya döndüren fonksiyonun sonucu değiştiriliyor, kayıt güncellenmiyor | bug_risk |
| | B | Listeyi yerinde sıralayan yardımcı, çağıranın sırasını bozuyor | bug_risk |
| | B | Diskten okuyup ayrıştıran fonksiyon döngüde, önbellekli sürümü var | performance |
| | B | Yalnız idempotent işler için olan yeniden deneme, kayıt oluşturan işte | bug_risk |
| | D | Kullanıcı girdisiyle `os.system` (komut enjeksiyonu) | security |
| | D | Döngü içinde `re.compile` | performance |
| 07 bilet | B | Küçük sayının yüksek yetki olduğu rol sıralaması ters kontrol ediliyor | security |
| | B | CSRF'yi kapatan dekoratör, oturum çerezli tarayıcı isteğinde | security |
| | B | Güvensiz varsayılanlı çerez fonksiyonu oturum çerezi için | security |
| | B | Küme (set) döndüren fonksiyonun sonucu indeksleniyor | bug_risk |
| | B | Sığ birleştirme iç içe ayarları siliyor | bug_risk |
| | D | `pickle.loads` ile istek gövdesi | security |
| | D | Bir dalda `return` unutulmuş (None döner) | bug_risk |
| 08 blog | B | Repoda olan yardımcı (slugify) farklı davranışla yeniden yazılıyor | readability, bug_risk |
| | B | Başka modülün iç (`_`) fonksiyonu kullanılıyor, açık sürümü var | readability |
| | B | Varsayılanı herkese açık olan depolamaya özel dosya kaydediliyor | security |
| | B | Süreç genelindeki dil ayarı istek içinde değiştirilip geri alınmıyor | bug_risk |
| | B | Toplam için bütün yazılar (gövdeleriyle) yükleniyor, sayma fonksiyonu var | performance |
| | D | `finally` içinde `return` hatayı yutuyor | bug_risk |
| | D | Döngüde `open` kapatılmıyor | bug_risk, performance |
