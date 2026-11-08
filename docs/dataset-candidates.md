# Test Veri Seti: Aday Depolar

**Durum:** İP1, depo seçimi başladı. Son seçim İP2'nin ilk haftasında yapılacak.
**Hedef:** 3–5 depo · 40–50 PR · ~100 bilerek eklenmiş hata (ayrıntılar: [architecture.md §8](architecture.md#8-deney-tasarımı))

## Seçim ölçütleri

1. **Lisans:** MIT, Apache-2.0 veya BSD gibi değiştirip yayımlamaya izin veren bir lisans.
2. **Boyut:** Orta büyüklükte. Kaynak kod (test/doküman hariç) yaklaşık 10–30 dosya; RAG indekslemesi hızlı, ama dosyalar arası ilişki kurulabilecek kadar büyük.
3. **Dosyalar arası çağrılar:** Fonksiyonların başka modüllerdeki fonksiyonları çağırması. `needs_context` tipindeki hatalar (başka dosyaya bakmadan anlaşılmayan) ancak böyle depolarda üretilebilir; RAG'ın etkisi bu hatalarda ölçülecek.
4. **Kategori çeşitliliği:** Dört kategoriye (hata riski, güvenlik, performans, okunabilirlik) doğal olarak hata eklenebilmeli.
5. **Aktif ve tanınmış:** Bakımı süren, iyi yazılmış kod. Böylece eklenen hatalar dışında modelin "gerçek" sorun bulma ihtimali düşük olur.

## Kısa liste

Veriler GitHub API'sinden alınmıştır (8 Kasım 2026).

| Depo | Lisans | Kaynak .py dosyası* | Yıldız | Neden uygun? |
|---|---|---|---|---|
| [arrow-py/arrow](https://github.com/arrow-py/arrow) | Apache-2.0 | 10 | 9,0K | Tarih/saat dilimi mantığı: sınır durumları ve **hata riski** için zengin; `parser` ↔ `arrow` ↔ `locales` arasında yoğun çağrı |
| [marshmallow-code/marshmallow](https://github.com/marshmallow-code/marshmallow) | MIT | 15 | 7,2K | Doğrulama/serileştirme: eksik doğrulama (**güvenlik**) ve `schema` ↔ `fields` ↔ `validate` bağımlılıkları |
| [simonw/sqlite-utils](https://github.com/simonw/sqlite-utils) | Apache-2.0 | 10 | 2,2K | SQL üretimi: **SQL injection** ve sorgu **performansı** hataları için doğal ortam |
| [jazzband/tablib](https://github.com/jazzband/tablib) | MIT | 28 | 4,8K | Çok formatlı içe/dışa aktarım: format modülleri ortak çekirdeği çağırıyor; **performans** ve **okunabilirlik** |
| [psf/requests](https://github.com/psf/requests) | Apache-2.0 | 20 | 54,7K | HTTP istemcisi: TLS doğrulama, yönlendirme, kimlik bilgisi sızıntısı gibi **güvenlik** hataları; model bu kodu iyi tanıyor olabilir (bkz. riskler) |

\* `tests/`, `docs/`, `examples/` klasörleri hariç.

**Yedekler:** [fastapi/typer](https://github.com/fastapi/typer) (MIT), [pallets/click](https://github.com/pallets/click) (BSD-3), [encode/httpx](https://github.com/encode/httpx) (BSD-3).

**Önerilen başlangıç:** arrow, marshmallow, sqlite-utils, tablib. Dört kategoriyi dengeli şekilde kapsıyorlar.

## Riskler

- **Ezber riski:** Çok popüler depoların (özellikle `requests`) kodu modelin eğitim verisinde yer alıyor olabilir. Bu, modelin "orijinal" kodu tanıyıp değişikliği fark etmesini kolaylaştırabilir. Daha az bilinen bir depo (ör. `sqlite-utils`, `tablib`) ile karşılaştırma yapılması bu etkiyi görmeyi sağlar.
- **Gerçek hatalar:** Eklenmeyen ama gerçekten var olan bir hata bulunursa bu yanlış alarm sayılmamalı; elle kontrol edilip not edilmeli.

## Hata ekleme süreci (İP2)

1. Depo fork'lanır, belirli bir commit sabitlenir (`base_commit`).
2. Her PR için yeni bir dal açılır; gerçekçi bir değişiklik (yeni özellik, refactor) yapılır ve içine 1–4 hata eklenir.
3. Doğru cevap JSON'u yazılır: `file`, `line`, `category`, `severity`, `description`, `needs_context`.
4. Diff `git diff base_commit..dal` ile üretilir. Değerlendirme GitHub'a PR açmadan, diff'ler üzerinden `eval/` scriptleriyle çalışır.
5. Hataların yaklaşık üçte biri `needs_context: true` olmalı (RAG etkisini ölçmek için).

Haftalık hedef: ~15 PR (İP2'nin 3 haftasında 45 PR).
