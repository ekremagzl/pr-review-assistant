# Ana model seçimi: kural (sonuç görülmeden yazıldı, 3 Aralık 2026)

**Soru:** v5 eğitmeden, daha büyük hazır bir açık model (RAG ile) bizim ince ayarlı 7B'den daha iyi mi?

**Adaylar** (Kaggle T4 x2, Ollama, 4-bit; lisans Hugging Face etiketine göre Apache-2.0):

| Ollama adı | Boyut |
|---|---|
| `qwen3-coder:30b` | 18,6 GB |
| `mistral-small3.2:24b` | 15,2 GB |
| `gpt-oss:20b` | 13,8 GB |
| `qwen2.5-coder:7b` (kontrol: laptopta ölçülen B ile karşılaştırılır) | 4,7 GB |

**Ölçüm:** `eval/kaggle_bench.py`. İstemler botla aynı kodla üretilir. İP2 seti (10 PR, 33 hata, RAG'sız) ve iki RAG demosu (14 hata, 10'u
bağlam gerektirir; RAG'sız ve RAG'lı). RAG bağlamı önceki ölçümlerde kayıtlı olanla aynıdır. Her bulgu botun doğrulama katmanından geçer.
temperature 0, seed 42, JSON şeması, tek çalıştırma. Bottan farkı: cevap sınırı 2048 yerine 4096 token (gpt-oss cevaptan önce düşünüyor).

## Kural

Aday ancak **üç şartı birden** sağlarsa ana model olur:

1. İP2 F1 en az **0,65** (belgedeki hedef; bizim en iyi 7B 0,60, Gemini 0,87).
2. RAG'lı demolarda bağlam hatalarının en az **4/10**'u bulunur. Açıklaması elle okunup doğru bulunmayan eşleşme sayılmaz.
3. RAG'lı demolarda yanlış alarm en fazla **2**.

- Birden çok aday geçerse İP2 F1'i en yüksek olan seçilir. Fark 0,03'ten azsa küçük olan seçilir (sunucusu daha ucuz).
- Hiçbiri geçmezse v5'e dönülür (`docs/v5-veri-plani.md`).
- Kontrol modeli (7B) laptoptaki B sonucundan (doğrulamalı F1 0,385) çok farklı çıkarsa önce sebebi bulunur, seçim yapılmaz.

## Sınırlılıklar

- Set küçük ve projeyi yapanlar yazdı. Birkaç model arasından en iyisini seçmek sonucu iyimser gösterir. Raporlanacak asıl sayı,
  seçimden sonra hazırlanan görülmemiş sette ölçülecek.
- Tek çalıştırma: küçük farklar anlamlı sayılmaz.
- Bu modeller geliştirme laptopunda (15,4 GB RAM) çalışmaz; ekran kartlı sunucu gerekir.

## Sunucu fiyatı (AWS EC2, Linux, isteğe bağlı; AWS fiyat dosyası)

Önce Frankfurt düşünülmüştü (1 Aralık fiyatları). Sunucu sonunda `us-east-1`'de kuruldu (GPU kotası orada onaylandı,
fiyatı da daha düşük); geçerli fiyatlar sağdaki sütun.

| Makine | GPU belleği | Frankfurt (1 Aralık 2026) | **us-east-1 (11 Aralık 2026)** |
|---|---|---|---|
| `g4dn.xlarge` | 16 GB (T4) | 0,658 $ | **0,526 $** |
| `g6.xlarge` | 24 GB (L4) | 1,006 $ | 0,805 $ |
| `g5.xlarge` | 24 GB (A10G) | 1,258 $ | 1,006 $ |
| `t3.medium` (GPU yok; bot, veritabanı, panel) | - | 0,048 $ | 0,042 $ |

Disk, trafik ve vergi dahil değil. GPU belleği sütunu makine türünün bilinen özelliğidir, fiyat dosyasından okunmadı. Yeni hesapta GPU kotası
açık olmayabilir; kontrol edilmedi.

## Sonuç (Kaggle T4 x2, Ollama 0.40.19, 4 Aralık 2026)

Dört modelin dördü de tamamen ekran kartı belleğine sığdı (`ollama ps`, GPU payı %100).

| Model | İP2 F1 (P / R) | İP2 yanlış alarm | Demo RAG'lı: bağlam hatası (puanlayıcı → elle doğrulanan) | Demo RAG'lı yanlış alarm | İP2 ort. süre |
|---|---|---|---|---|---|
| `qwen3-coder:30b` | **0,732** (0,68 / 0,79) | 12 | 6 → **3** | 6 | 10,7 sn |
| `gpt-oss:20b` | 0,571 (0,50 / 0,67) | 22 | 8 → **8** | 1 | 26,9 sn |
| `mistral-small3.2:24b` | 0,625 (0,65 / 0,61) | 11 | 2 | 1 | 32,4 sn |
| `qwen2.5-coder:7b` (kontrol) | 0,313 (0,26 / 0,39) | 37 | 5 | 7 | 51,0 sn |

**Elle doğrulama (kural 2):** Puanlayıcı yalnızca satır (±3) ve kategoriye bakıyor. Eşleşen bulguların açıklamaları okundu.
- `qwen3-coder:30b`: `admin.py:26` (get_user None) ile `admin.py:27` (send_email argümanları ters) eşleşmeleri yanlış: bulgular zayıf şifre ve boş e-posta gövdesinden bahsediyor. `bookings.py:55` açıklaması karışık (tarihleri "ters çevirme"den bahsediyor), sayılmadı. Doğru sayılanlar: MD5, saat dilimi, ödeme sonucu. `bookings.py:66` doğru bulundu, ama puanlayıcı yanlış bulguyla eşleştirmiş (doğru açıklama yanlış alarm listesinde).
- `gpt-oss:20b`: sekiz eşleşmenin sekizi doğru. `admin.py:26` için puanlayıcı yanlış bulguyu eşleştirmiş; doğru açıklama (user None) yanlış alarm listesinde.

**Kontrol modeli:** Laptoptaki B 0,385, Kaggle 0,313. Sebep bulundu: `02_refunds` PR'ında model aynı cümleyi 4096 token boyunca tekrarladı (yarım JSON, 0 bulgu; laptopta bu PR'da 3 doğru vardı). Diğer dokuz PR'ın beşinde sonuç aynı ya da bir bulgu farklı; GPU/CPU hesap farkı ve daha uzun cevap sınırı yanlış alarmı biraz artırdı. "Çok farklı" sayılmadı.

**Kurala göre:** Hiçbir aday üç şartı birden sağlamadı. `qwen3-coder:30b` 1. şartı geçiyor, 2. (3/10) ve 3. (6 yanlış alarm) şartları geçmiyor. `gpt-oss:20b` 2. ve 3. şartları geçiyor, 1. şartı (0,571) geçmiyor. `mistral-small3.2:24b` 1. ve 2. şartı geçmiyor. Kural "hiçbiri geçmezse v5" diyor. Karar kullanıcıda; kural değiştirilirse raporda açıkça yazılacak.

**Ek bilgi (kural dışı):** İP2'de `gpt-oss:20b`'nin 22 yanlış alarmının 10'u, `qwen3-coder:30b`'nin 12'sinin 5'i doğru satırda ama farklı kategoride. Temiz iki PR'da `qwen3-coder:30b` hiç yanlış alarm vermedi. Sunucu: 13,4 GB'lık `gpt-oss:20b` 16 GB'lık T4'e (`g4dn.xlarge`, Frankfurt 0,658 $/saat) sığar; 19,8 GB'lık `qwen3-coder:30b` 24 GB'lık karta (`g6.xlarge`, Frankfurt 1,006 $/saat) ihtiyaç duyar. (O günkü fiyatlar; kurulan sunucunun bölgesi ve fiyatı yukarıdaki tabloda.)

## Kural değişikliği (4 Aralık 2026, yeni set hazırlanmadan ve hiçbir model çalıştırılmadan yazıldı)

**Ne değişti:** Kural "hiçbiri geçmezse v5" diyordu. Kullanıcı v5 yerine kararı daha büyük, görülmemiş bir sette vermeyi seçti.
**Neden:** Eski set küçük (İP2: 10 PR; RAG: 2 demo, 10 bağlam hatası). Sonuçlar birbirine ters (biri 1. şartta, öteki 2. ve 3. şartta iyi),
fark birkaç hataya dayanıyor. v5'e 18 günde yer açmak panel, AWS ve raporu riske atıyordu. Değişiklik sonuç görüldükten sonra yapıldığı için
raporda açıkça yazılacak.

**Finalistler:** `qwen3-coder:30b` ve `gpt-oss:20b`. `mistral-small3.2:24b` iki şartı birden geçmediği için çıkarıldı.

**Yeni set:** `docs/yeni-test-seti-plani.md`. Etiketler model çalıştırılmadan yazılır ve değiştirilmez.

**Şartlar** (aynı üç şart, yeni setin boyutuna göre ölçeklendi):

1. Bölüm 1'de (diff'ten görülen hatalar, RAG'sız) F1 en az **0,65**.
2. Bölüm 2'de (RAG'lı vakalar) bağlam hatalarının en az **%40**'ı bulunur (eski 4/10). Elle doğrulanır.
3. Bölüm 2'de (RAG'lı) yanlış alarm, vaka başına ortalama en fazla **1** (eski: 2 demoda en fazla 2).

**Elle doğrulama:** Eski ölçümde puanlayıcı iki kez doğru açıklamayı yanlış alarm listesine koydu. Bu yüzden her bağlam hatası için
±3 satırdaki bütün bulgular okunur. Hatayı doğru açıklayan bir bulgu varsa hata bulunmuş sayılır, puanlayıcının eşleştirdiği öteki bulgu
yanlış alarm olur. Toplam yanlış alarm sayısı bu takastan etkilenmez. 1. şart puanlayıcıyla hesaplanır, eskisi gibi.

**Karar:**
- İkisi de geçerse 1. bölüm F1'i yüksek olan seçilir. Fark 0,03'ten azsa küçük olan (`gpt-oss:20b`, sunucusu daha ucuz) seçilir.
- Biri geçerse o seçilir.
- İkisi de geçmezse daha çok şartı geçen seçilir. Eşitse 2. şartta oranı yüksek olan seçilir: projenin ana katkısı RAG
  (danışman, 1 Aralık: "RAG yoksa projenin anlamı yok"). Hedefe ulaşılamadığı raporda açıkça yazılır. v5'e bu takvimde dönülmez.

**Raporlanacak sayı:** Seçim bu sette yapılacağı için iki finalistten iyisinin sayısı biraz iyimser olur. Bölüm 3 (gerçek hatalar) seçimde
kullanılmaz; seçimden etkilenmeyen sayı odur.

## Yeni set sonucu (Kaggle T4 x2, Ollama 0.40.21, 10 Aralık 2026)

Defter: `eval/kaggle_newset.py` (62 istem, RAG bağlamı Kaggle'da botun koduyla; 21 bağlamın 21'i üretildi, sha256 kontrolleri tuttu).
İki model de tamamen ekran kartı belleğinde çalıştı; 124 cevabın hepsi tam (yarım ya da bozuk JSON yok). Eski ölçümde Ollama 0.40.19'du.

| | `qwen3-coder:30b` | `gpt-oss:20b` | Şart |
|---|---|---|---|
| **1.** Bölüm 1 F1 (RAG'sız, 20 PR, 42 hata) | 0,577 (P 0,48 / R 0,71; 32 yanlış alarm) | 0,427 (P 0,40 / R 0,45; 28) | ≥ 0,65 → ikisi de ✗ |
| Bölüm 1, kategoriye bakmadan F1 (bilgi) | 0,750 | 0,494 | |
| **2.** Bölüm 2 RAG'lı, bağlam hatası: puanlayıcı → **elle doğrulanan** | 16/30 → **10/30 (%33)** ✗ | 18/30 → **16/30 (%53)** ✓ | ≥ %40 (12/30) |
| **3.** Bölüm 2 RAG'lı, yanlış alarm (6 vaka) | 20 (vaka başına 3,3) ✗ | 20 (3,3) ✗ | ≤ 6 |
| Bölüm 2 RAG'sız → RAG'lı, bulunan hata (bilgi) | 18 → 24 / 42 | 16 → 27 / 42 | |
| Bölüm 3 (gerçek hatalar, seçimde yok) F1 RAG'sız → RAG'lı | 0,349 → 0,354 (R 0,65 → 0,82) | 0,364 → 0,345 (R 0,59 → 0,59) | |
| Ortalama süre (B1 / B2 / B3) | 13,7 / 18,1 / 12,4 sn | 18,3 / 40,6 / 20,5 sn | |

**Elle doğrulama (2. şart):** her bağlam hatası için ±3 satırdaki bütün bulgular okundu (`eval/rag_cases/elle_dogrulama_K2.md`,
kararlar ve gerekçeleri `elle_dogrulama_K2_kararlar.json`). Yalnızca hatanın nedenini doğru açıklayan bulgu sayıldı. Yeri ve konusu doğru
ama nedeni ya da sonucu yanlış olanlar "kısmen" diye ayrıca yazıldı: qwen3-coder 4, gpt-oss 2.
- `qwen3-coder:30b`: puanlayıcının 16 eşleşmesinin 7'si hatayı doğru açıklamıyor (3'ü kısmen); 1 doğru açıklama yanlış kategoride olduğu
  için eşleşmemiş. 16 − 7 + 1 = 10.
- `gpt-oss:20b`: 18 eşleşmenin 5'i hatayı doğru açıklamıyor (1'i kısmen); 3 doğru açıklama kategori farkı yüzünden eşleşmemiş; 1 hatada
  puanlayıcı yanlış bulguyu eşleştirmiş, doğru açıklama yanlış alarm listesinde (eski ölçümdeki durumun aynısı). 18 − 5 + 3 = 16.
- Kural kategori şartı koymuyor; kategori de tutanlar: qwen3-coder 9, gpt-oss 12 (%40, yine geçiyor).

**Kurala göre:** İkisi de üç şartı birden geçmiyor. `gpt-oss:20b` bir şartı (2.), `qwen3-coder:30b` hiçbirini geçmiyor. Kural: "ikisi de
geçmezse daha çok şartı geçen seçilir." **Ana model: `gpt-oss:20b`.**

**Karar yoruma dayanıklı mı?** Dört tutarlı okumanın dördünde de sonuç aynı:
- Yalnız "doğru" sayılırsa: gpt-oss 16, qwen 10 → yalnız gpt-oss 2. şartı geçer.
- "Kısmen"ler de sayılırsa: gpt-oss 18, qwen 14 → ikisi de geçer, eşitlikte 2. şart oranı yüksek olan gpt-oss.
- Kategori de istenirse: gpt-oss 12, qwen 9 → yalnız gpt-oss geçer. Kategori + kısmen: gpt-oss 14, qwen 12 → ikisi de geçer, gpt-oss yüksek.
- Puanlayıcı sayısı (elle doğrulamasız): gpt-oss 18, qwen 16 → yine gpt-oss.

**Raporda açıkça yazılacak:**
- Hedefe ulaşılamadı: F1 0,65'in altında, yanlış alarm vaka başına 1'in üstünde (ikisi de 3,3).
- İki model farklı işlerde iyi: `qwen3-coder:30b` diff'ten görülen hatalarda belirgin biçimde daha iyi (F1 0,577'ye 0,427; kategoriye
  bakmadan 0,750'ye 0,494) ve daha hızlı; `gpt-oss:20b` başka dosyaya bakmayı gerektiren hatalarda daha iyi (16'ya 10). Kural,
  danışmanın "RAG yoksa projenin anlamı yok" yorumu yüzünden eşitlikte RAG'ı öne alıyor; burada eşitlik bile yok, gpt-oss tek şartı geçen.
- Bölüm 3'te (seçimden etkilenmeyen gerçek hatalar) iki modelin F1'i aynı düzeyde (~0,35); RAG F1'i değiştirmedi, qwen3-coder'da
  bulunan hata arttı (11 → 14 / 17), yanlış alarm da arttı (35 → 48).
- Elle doğrulamayı tek kişi (Claude) yaptı; gerekçeler dosyada, ikinci kişi tarafından kontrol edilebilir.
- Sunucu: `gpt-oss:20b` (13,4 GB) 16 GB'lık T4'e sığar → `g4dn.xlarge`, `us-east-1`'de 0,526 $/saat (kurulum: `docs/kurulum-docker.md`).

**Bot ayarları (11 Aralık 2026):** Bot artık ölçümdeki ayarlarla çalışıyor (`app/llm.py` `ollama_settings`):
- `LLM_PROVIDER=ollama` seçilince varsayılan model `gpt-oss:20b`. Eski deneyler `LLM_MODEL` ile tekrarlanabilir.
- `gpt-oss` modellerinde düşünme seviyesi `low`, cevap sınırı 4096 token. Diğer modeller İP2'deki gibi düşünmeden, 2048 token.
- İkisi de `.env`'den değiştirilebilir: `OLLAMA_THINK` (off/low/medium/high), `OLLAMA_NUM_PREDICT`.
- Testler (`tests/test_llm_format.py`) Ollama'ya giden isteğin gövdesini ağa çıkmadan kontrol ediyor. İlk canlı test 11 Aralık'ta AWS'de yapıldı (`docs/kurulum-docker.md`).

**Daha büyük model? (12 Aralık 2026, karar: `gpt-oss:20b`'de kalınır)**
- Sunucuda çalışabilecek modelin sınırını ekran kartının belleği belirler. `g4dn.xlarge`'ın T4 kartında 15 GB var;
  `gpt-oss:20b` bunun 12 GB'ını kullanıyor.
- Daha büyük kartlar (`us-east-1`, 11 Aralık fiyatları):
  - `g6e.xlarge`: 48 GB, 1,861 $/saat; ~40 GB'lık modeller sığar.
  - `g6.12xlarge`: 4 × 24 GB, 4,602 $/saat; `gpt-oss:120b` sığar ama yeni kota ister (48 vCPU).
- Kalınma nedenleri:
  - Daha büyük bir aday (`qwen3-coder:30b`) aynı kuralla ölçüldü ve bağlam hatalarında belirgin biçimde zayıf kaldı.
  - Yeni bir model ancak aynı setle ve kuralla ölçülerek seçilebilir; 32 GB'ı aşan modeller Kaggle'da ölçülemiyor.
  - Teslime kalan süre buna yetmiyor.
- Gelecek çalışma: daha büyük GPU ile `gpt-oss:120b` gibi modellerin aynı kuralla denenmesi.
