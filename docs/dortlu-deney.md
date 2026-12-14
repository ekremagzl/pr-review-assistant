# Dörtlü deney: API modeli / yerel model × RAG'sız / RAG'lı (İP3)

Danışmanın İP2 sunumundaki isteği (1 Aralık 2026): aynı PR'larda RAG'sız ve RAG'lı çıktı yan yana. Plan `docs/architecture.md` §8'de.
Burada dört yapılandırma, ana model kararından sonra hazırlanan yeni test setinde (`docs/yeni-test-seti-plani.md`) ölçüldü.

| | RAG'sız | RAG'lı |
|---|---|---|
| **API modeli:** `gemini-3.5-flash`, thinking=low (botun Gemini ayarı) | Y1 | Y2 |
| **Yerel model:** `gpt-oss:20b`, think=low (botun ana modeli, `docs/model-secimi.md`) | Y3 | Y4 |

Planda yerel model Qwen2.5-Coder'dı; ana model kararı (10 Aralık) `gpt-oss:20b` olduğu için deney onunla yapıldı.

## Yöntem

- **Aynı istemler:** 62 istem. Bölüm 1 yalnız RAG'sız (20), Bölüm 2 ve 3 iki modda (6 + 6, 15 + 15). Gemini'ye gönderilen istemler
  Kaggle'daki istemlerle karakteri karakterine aynı (62/62 karşılaştırıldı, 12 Aralık).
- **Aynı RAG bağlamı:** bağlamlar bir kez, Kaggle'da botun RAG koduyla üretildi (`nomic-embed-text`, bütçe 2000 token) ve
  `eval/kaggle_yeni_sonuc.json`'a kaydedildi. Gemini ölçümü bunları aynen kullandı; iki model aynı ek kodu gördü.
- **Aynı puanlama:** `score.py` (aynı dosya, satır ±3, aynı kategori, bire bir) ve aynı içe aktarma kodu (`eval/kaggle_newset.py`).
  Bölüm 2'nin 30 bağlam hatası elle doğrulandı (aşağıda).
- **Yerel model (Y3, Y4):** Kaggle T4 x2, Ollama 0.40.21, 10 Aralık 2026 (model kararı ölçümünün aynısı; yeniden çalıştırılmadı).
- **Gemini (Y1, Y2):** `eval/gemini_newset.py`, Google Gemini API ücretsiz katman, 12–14 Aralık 2026 (ücretsiz kota yüzünden üç gün: 20 + 21 + 21 istem). Botun yedek model zinciri
  kapatıldı; bütün cevaplar tek modelden. API `gemini-3.5-flash` isteğine 62 cevabın hepsinde sürüm olarak `gemini-3.6-flash` bildirdi
  (Google'ın yönlendirmesi; bot da aynı adı kullandığı için canlıda da bu sürüm çalışıyor).
- **Süreler karşılaştırılmaz:** Gemini Google'ın sunucusunda, yerel model Kaggle'ın GPU'sunda çalıştı; sunucudaki (AWS T4) süreler
  `docs/kurulum-docker.md`'de.

## Bölüm 1: diff'ten görülen hatalar (20 PR, 42 hata, yalnız RAG'sız)

| | Doğru / yanlış alarm / kaçan | Kesinlik | Duyarlılık | F1 | Kategorisiz F1 |
|---|---|---|---|---|---|
| Y1 Gemini | 32 / 5 / 10 | 0,86 | 0,76 | **0,810** | 0,861 |
| Y3 gpt-oss | 19 / 28 / 23 | 0,40 | 0,45 | **0,427** | 0,494 |

Bu bölümde RAG'a gerek yok; modelin kendi gücünü gösterir. Gemini, model kararındaki 0,65 hedefini rahatça geçiyor; yerel modeller
geçemedi.

## Bölüm 2: başka dosyaya bakmayı gerektiren hatalar (6 vaka, 42 hata, 30'u bağlam hatası)

| | Bulunan hata | Bağlam hatası (elle) | Yanlış alarm |
|---|---|---|---|
| Y1 Gemini, RAG'sız | 18/42 | 7/30 * | 3 |
| **Y2 Gemini, RAG'lı** | **35/42** | **28/30** | 4 |
| Y3 gpt-oss, RAG'sız | 16/42 | 8/30 * | 22 |
| **Y4 gpt-oss, RAG'lı** | **27/42** | **16/30** | 20 |

\* RAG'sız modda bağlam hataları elle doğrulanmadı, puanlayıcının sayısı.

**RAG'ın etkisi:**
- Bağlam hatalarında RAG iki modelde de belirleyici: Gemini 7 → 28, gpt-oss 8 → 16. RAG'sız iki model aynı yerde; fark RAG'lı modda açılıyor.
- RAG yanlış alarmı artırmıyor: Gemini 3 → 4, gpt-oss 22 → 20.
- Büyük model, eklenen bağlamı çok daha iyi kullanıyor (30'da 28'e 16).

**Elle doğrulama:** ölçüt model kararındakinin aynısı. ±3 satırdaki bütün bulgular okundu; yalnızca hatanın nedenini doğru açıklayan
bulgu sayıldı (`eval/rag_cases/elle_dogrulama_G2.md`, kararlar `elle_dogrulama_G2_kararlar.json`; gpt-oss için `..._K2...`).
- Gemini: puanlayıcı 26 saydı; 2 doğru açıklama kategori farkı yüzünden eşleşmemişti (`tickets/routes/orders.py:47`,
  `blog/routes/posts.py:31`). Puanlayıcının 26 eşleşmesinin hepsi hatayı doğru açıklıyor. 26 + 2 = 28. Bulunamayanlar:
  `cargo/routes/alerts.py:17` (metin olarak dönen "false" ayarı) ve `clinic/routes/appointments.py:60` (ayarda 48 olan sınır kodda 24).
- gpt-oss: puanlayıcı 18; 5'i hatayı doğru açıklamıyor, 3 doğru açıklama kategori yüzünden eşleşmemiş → 16 (`model-secimi.md`).

## Bölüm 3: gerçek hatalar (15 açık kaynak PR, seçimde kullanılmadı)

Gerçek issue ve düzeltmelerden kurulan 15 PR, 17 hata (`eval/real_cases/`). Puanlayıcının sayısı (bu bölüm iki model için de elle
doğrulanmadı); kategorisiz F1 bu bölümde aynı çıktı.

| | Doğru / yanlış alarm / kaçan | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|---|
| Y1 Gemini, RAG'sız | 9 / 6 / 8 | 0,60 | 0,53 | 0,562 |
| **Y2 Gemini, RAG'lı** | **14 / 4 / 3** | 0,78 | 0,82 | **0,800** |
| Y3 gpt-oss, RAG'sız | 10 / 28 / 7 | 0,26 | 0,59 | 0,364 |
| **Y4 gpt-oss, RAG'lı** | **10 / 31 / 7** | 0,24 | 0,59 | **0,345** |

- **Gemini'de RAG gerçek PR'larda da işe yarıyor:** 6 hata yeni bulundu (operator_secret, sequentia_dtwi, mobly_logcat,
  resumable_media_range'in 2'si, syrupy_location), 1 hata kaybedildi (datastore_id_or_name); yanlış alarm 6 → 4.
- **gpt-oss'ta RAG gerçek PR'larda fark yaratmadı:** bulunan hatalar aynı sayıda (birini kazandı, birini kaybetti), yanlış alarm 28 → 31.
  Bağlamı kullanabildiği sentetik vakalarda (Bölüm 2) kazanç var, daha dağınık gerçek kodda yok.
- 17 hata küçük bir sayı; tek tek vakalar sonucu çok değiştirir. Yön (Gemini'de belirgin kazanç, gpt-oss'ta kazanç yok) raporlanır,
  kesin oran değil.

## Sınırlılıklar

- Bölüm 1'de kod gerçek açık kaynak depolardan, hatalar bilerek eklendi; Bölüm 2'nin vakaları bu proje için yazıldı (sentetik) ve bağlam hataları bilerek "başka dosyaya bakmadan görülemez" diye tasarlandı.
  Bu yüzden Bölüm 2, RAG'ın en çok işe yarayacağı durumu ölçer; gerçek PR'lardaki etkisi için Bölüm 3'e bakılmalı.
- Elle doğrulamayı Claude yaptı; kararlar ve gerekçeleri dosyada, tek tek kontrol edilebilir.
- Her yapılandırma bir kez çalıştırıldı (tekrar yok); küçük farklar gürültü olabilir. Büyük farklar (28'e 16, 0,81'e 0,43) için bu
  önemli değil.
- Gemini ücretsiz katmanda ölçüldü: gönderilen içerik Google tarafından kullanılabilir (setteki kod açık kaynak ya da bu proje için yazılmış
  örnekler). Ücretsiz katmanda günde model başına ~20 istek sınırı olduğu için ölçüm üç güne yayıldı.

## Sonuç

- **RAG projenin değerini taşıyor:** başka dosyaya bakmayı gerektiren hatalar RAG olmadan iki modelde de çoğunlukla kaçıyor (30'da 7–8),
  RAG ile 16 (yerel) ve 28'e (Gemini) çıkıyor. Gerçek PR'larda (Bölüm 3) RAG Gemini'de F1'i 0,56'dan 0,80'e çıkardı; yerel modelde
  etkisi görülmedi (0,36 → 0,34). RAG'dan yararlanmak, bağlamı kullanabilecek güçte bir model istiyor.
- **API modeli belirgin biçimde daha doğru:** her ölçüde Gemini önde, en çok yanlış alarmda (Bölüm 2 RAG'lı: 4'e 20). Model kararının
  üç şartını (Bölüm 1 F1 ≥ 0,65; bağlam hatası ≥ 12/30; yanlış alarm ≤ 6) Gemini üçünü de geçiyor (0,810; 28/30; 4), yerel modeller
  geçemedi. Kural yalnızca yerel modeller için yazılmıştı; bu karşılaştırma bilgi amaçlı.
- **Yerel model neden ana model:** kod dışarı gönderilmiyor (özel depolar için), kullanım başına ücret ve kota yok, danışmanın İP2 isteği.
  Bedeli doğruluk. Bot iki sağlayıcıyı da destekliyor (`LLM_PROVIDER`); kullanıcı kodunu dışarı gönderebiliyorsa Gemini seçilebilir.
