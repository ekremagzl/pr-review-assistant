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

## Sunucu fiyatı (AWS EC2, Frankfurt, Linux, isteğe bağlı; AWS fiyat dosyası, 1 Aralık 2026)

| Makine | GPU belleği | Saatlik |
|---|---|---|
| `g4dn.xlarge` | 16 GB (T4) | 0,658 $ |
| `g6.xlarge` | 24 GB (L4) | 1,006 $ |
| `g5.xlarge` | 24 GB (A10G) | 1,258 $ |
| `t3.medium` (GPU yok; bot, veritabanı, panel) | - | 0,048 $ |

Disk, trafik ve vergi dahil değil. GPU belleği sütunu makine türünün bilinen özelliğidir, fiyat dosyasından okunmadı. Yeni hesapta GPU kotası
açık olmayabilir; kontrol edilmedi.
