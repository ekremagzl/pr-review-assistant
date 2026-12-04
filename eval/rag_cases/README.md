# RAG'sız / RAG'lı karşılaştırma vakaları

Her vakada 7 hata var: 5'i ancak repodaki başka koda bakınca anlaşılır (bağlam), 2'si diff'ten görülür (doğrudan).
Çalıştırma: `python eval/compare_rag.py --case <vaka> --provider gemini --model gemini-3.5-flash-lite --name <ad>`

## Gemini sonuçları (2026-12-02)

Model `gemini-3.5-flash-lite (thinking=low)`, bağlam bütçesi 2000 token, vaka başına 3 tekrar
(`A_gemini`, `A_gemini_r2`, `A_gemini_r3`). 01'in ilk tekrarı 2026-12-01'de yapıldı.

| Vaka | Mod | Bulunan (3 tekrar) | Toplam | Yanlış alarm | F1 |
|---|---|---|---|---|---|
| 01_shop_admin | RAG'sız | 4, 3, 3 | 10/21 | 0 | 0,645 |
| 01_shop_admin | RAG'lı | 6, 5, 6 | 17/21 | 4 | 0,810 |
| 02_hotel_booking | RAG'sız | 3, 3, 2 | 8/21 | 0 | 0,552 |
| 02_hotel_booking | RAG'lı | 3, 4, 3 | 10/21 | 0 | 0,645 |
| **Toplam** | RAG'sız | | 18/42 | 0 | **0,600** |
| **Toplam** | RAG'lı | | 27/42 | 4 | **0,740** |

Hata türüne göre (iki vaka, 3 tekrar): bağlam gerektirenler 7/30 → 17/30, doğrudan görülenler 11/12 → 10/12.

## Notlar

- 02'de gerekli bağlamın tamamı getirildi. Buna rağmen üç bağlam hatası (dahil/hariç gece, `canceled` yazımı,
  `full_profile`) hiçbir tekrarda bulunmadı. Yani buradaki sınır getirme değil, modelin bağlamı kullanması.
- 02'deki saat dilimi hatasını (41) RAG'sız mod da 3/3 buldu: model bunu tahmin ediyor ("muhtemelen"). Bağlam gerektiren
  hata olarak etiketli kaldı, ama RAG'ın farkını göstermiyor.
- 01'deki 4 yanlış alarmın 2'si aslında doğru bulgu: MD5 hatası 25. satır yerine import satırında (3) raporlandı.
  Biri doğru hatayı farklı kategoriyle yazdı (orders.py:23), biri gerçek yanlış alarm (admin.py:30). Etiketler
  sonuca göre değiştirilmedi, puan olduğu gibi bırakıldı.
- 02'nin etiketleri model çalıştırılmadan önce yazıldı ve 7 hatanın hepsi kod çalıştırılarak doğrulandı.
- Sınırlama: yalnızca 2 vaka var ve ikisi de bu proje için yazıldı. Tekrarlar bağımsız örnek sayılmaz. Genel bir sonuç
  için gerçek PR'lardan oluşan bir test gerekir (SWE-PRBench, CR-Bench; bkz. `docs/dataset-candidates.md`).
- 02'deki bağlam hatası türleri v4'ün bağlam şablonlarına konmamalıdır (`training/context_templates.py`).
- İstisna: saat dilimi hatasının tek fonksiyonluk hali (`naive_aware_datetime`) v2'den beri eğitim verisinde var.
  İnce ayarlı modeller 02'de ölçülürken 41. satır "görülmeyen tür" sayılmamalı; kalan 4 bağlam türü görülmemiş.

## Yeni vakalar 03-08 (4 Aralık 2026, model seçimi için)

Plan ve tür listesi: `docs/yeni-test-seti-plani.md` (Bölüm 2). Etiketler hiçbir model çalıştırılmadan yazıldı.

| Vaka | Konu | Bağlam hatası türleri |
|---|---|---|
| 03_library | Kütüphane ödünç | üreteç iki kez dolaşılıyor, yerinde değiştiren fonksiyonun None sonucu, 1'den başlayan sayfa, argümana bakmayan önbellek, limitsiz arama |
| 04_cargo | Kargo takip | ters sıralı liste, metin ayar değeri, liste yerine tek kimlik, şirket süzgecinin ezilmesi, beklemeli SMS döngüde |
| 05_clinic | Klinik randevu | Decimal * float, hata listesi döndüren doğrulayıcı, -1/0/1 karşılaştırma, herkese açık denetim akışı, ayardaki süre yerine sabit |
| 06_warehouse | Depo | yanlış istisna türü, kopya üzerinde değişiklik, yerinde sıralama, diskten okuma döngüde, idempotent olmayan işte yeniden deneme |
| 07_tickets | Etkinlik bileti | ters yetki sıralaması, CSRF'yi kapatan dekoratör, güvensiz çerez varsayılanı, set indeksleme, sığ birleştirme |
| 08_blog | Blog | repodaki slugify'ın yeniden yazılması, iç fonksiyon kullanımı, herkese açık depolama varsayılanı, süreç genelinde dil, toplam için bütün yazılar |

Her vakada 7 hata (5 bağlam, 2 doğrudan): toplam 42 hata, 30'u bağlam hatası.

- **Doğrulama:** her vakanın `verify.py` dosyası hataların gerçekten hata olduğunu kodu çalıştırarak gösterir
  (`python eval/rag_cases/03_library/verify.py`; veritabanı bellekte, ağ ve kabuk çağrıları sahte). 42/42 doğrulandı.
  İki doğrudan hatanın etkisi küçük ve notunda yazıyor: döngüde `re.compile` (re önbelleği var) ve `with`'siz `open` (CPython kapatır).
- **Kontrol:** `python eval/rag_cases/check_cases.py` (proje ortamıyla) diff'leri yazar ve her işaretin diff'te eklenen satırda olduğunu,
  notlarla işaretlerin birebir aynı olduğunu, aynı kategorideki iki hatanın en az 4 satır arayla durduğunu kontrol eder.
- **01 hakkında bilgi:** 01'de üç çift hata aynı kategoride ve 3 satırdan yakın (admin.py 22/25, 26/27; orders.py 21/24). Kaggle ölçümündeki
  yanlış eşleştirmelerin bir sebebi bu. 01 ölçüldükten sonra değiştirilmedi.
- Bu türler eğitim verisine konmaz.
