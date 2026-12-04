# Yeni test seti, Bölüm 3: gerçek hatalar (4 Aralık 2026)

Plan: `docs/yeni-test-seti-plani.md`. **Model seçiminde kullanılmaz.** Seçimden etkilenmeyen, raporlanacak sayı budur.

- **15 PR, 17 hata, 1 tartışmalı satır.** Her PR ayrı bir açık kaynak deposundan (MIT, BSD ya da Apache; metinler `THIRD_PARTY_LICENSES.md`).
  Hatalar gerçek: issue'da bildirilmiş, projede düzeltilmiş (SWE-rebench).
- 3 hata başka dosyaya bakmadan anlaşılmaz (`needs_context`), 14'ü diff'ten görülür. Kategoriler (alternatifler dahil): hata riski 17, güvenlik 4.
- Dosyalar: `testset_real.json` (`build_testset.py` biçimi + depo, commit, lisans, hatalı ve doğru satırlar), her PR klasöründe `pr.diff`.

## PR nasıl kuruldu
`docs/v5-veri-plani.md` §4 ile aynı (`training/real_data.py` → `convert`):
- base = düzeltmenin değiştirdiği fonksiyonun hiç olmadığı depo; head = fonksiyonun **hatalı** haliyle eklendiği depo.
- Diff yalnızca eklenen satırlardan oluşur; cevap diff'te görünmez. Etiket satırı, düzeltmenin değiştirdiği satırdır.
- Depo kodu arşivden yalnızca metin olarak okundu; kurulmadı, çalıştırılmadı. RAG bağlamı burada üretilmez, Kaggle'da botun koduyla üretilir.

## Seçim (model çalıştırılmadan)
1. `select_candidates.py`: yerel SWE-rebench dosyasından süzgeç: tek kaynak hunk'ı, en az bir silinen satır, en çok 8 değişen satır,
   issue metninde hata kelimesi var, özellik isteği kelimesi yok. Pilot kayıtları, pilot depoları ve Bölüm 1 depoları hariç.
   883 uygun kayıt (506 depo); tohum 44 ile karıştırılıp depo başına bir kayıt, ilk 70'i `candidates.txt`'ye yazıldı.
2. 70 aday elle okundu. Ölçüt: **issue metni olmadan, kodu okuyan bir inceleyici hatayı görebilir mi?** Alan bilgisi isteyenler
   (ör. IBAN uzunluğu, astropy birimi, GNU üçlüsü), dış kütüphane sürümüne bağlı olanlar ve özellik isteği olanlar atıldı. 14 kayıt kaldı.
3. Pilot örneğindeki 16 kayıttan aynı ölçütü geçen 4'ü eklendi (genrss, datastore, slack-events-api, conductr-cli): 18 kayıt (`sample.jsonl`).
4. Dönüştürmede 3 kayıt atıldı:
   - `mie-lab/trackintel` ve `pydicom/pydicom`: fonksiyon dönüştürücünün sınırından uzun.
   - `typesafehub/conductr-cli`: etiket belirsiz. Fonksiyon çıkış kodunu döndürüyor ve hemen altındaki fonksiyon da aynı kalıpta. Hata ancak çağıranlara bakınca anlaşılıyor. Kural gereği atıldı.
5. `tldextract` düzeltmesi tip ipucunu da değiştiriyor (`List` → `Iterable`). Bu satır hata sayılmadı, `maybe` (tartışmalı) olarak kaydedildi:
   bulgu yazılırsa ne doğru ne yanlış alarm sayılır.

| PR | Hata | Kategori | Bağlam |
|---|---|---|---|
| 01 pennylane | Bağlam yöneticisi `yield`'i try/finally'ye almıyor, istisnada durum geri yüklenmiyor | bug_risk | |
| 02 pyupgrade | `a and b and not c or d` parantezsiz (işlem önceliği) | bug_risk | |
| 03 beets | "Alan var mı" yerine değerin doğruluğuna bakılıyor | bug_risk | |
| 04 operator | Önbellekteki iç sözlük kopyalanmadan döndürülüyor | bug_risk | |
| 05 sequentia | Özellik başına DTW, tek boyutlu yerine çok boyutlu fonksiyonu çağırıyor | bug_risk | evet |
| 06 pyquery | `html()` öğenin ilk metnini kaçışsız ekliyor | bug_risk, security | |
| 07 mobly | Kabuk komutunda dosya yolu tırnaksız | bug_risk, security | |
| 08 resumable-media (2) | Yeniden denemede aralık başlangıcı `self.start`'ı hesaba katmıyor | bug_risk | evet |
| 09 tldextract | `namespace` parametresi yok sayılıp sabit ad alanına yazılıyor | bug_risk | |
| 10 flask_minify | `getattr` varsayılanı `None` değeri kapsamıyor | bug_risk | |
| 11 pre-commit-hooks | Boş dosyaya satır sonu ekleniyor | bug_risk | |
| 12 syrupy | Dosya adı alt dize olarak eşleniyor (`in`) | bug_risk | |
| 13 genrss | `isinstance` yanlış değişkene uygulanıyor | bug_risk | |
| 14 datastore | `self.id or self.name`: id 0 iken name dönüyor | bug_risk | |
| 15 slack-events-api (2) | Eksik zaman damgası ve imza başlığı kontrol edilmiyor | bug_risk, security | |

Her hatanın açıklaması `labels.json`'da. Etiketler hiçbir model çalıştırılmadan yazıldı ve sonradan değiştirilmez.

## Yeniden üretme
```
python -I eval/real_cases/select_candidates.py > eval/real_cases/candidates.txt
python -I eval/real_cases/build_sample.py
python -I eval/real_cases/fetch_repos.py          # 14 arşiv, 59 MB, training/data_v5_raw/repos/ (git dışı)
.venv/Scripts/python.exe eval/real_cases/convert_cases.py
python -I eval/real_cases/write_licenses.py
```

## Sınırlılıklar
- Gerçek hatalar ama PR yapay: hatalı fonksiyon yeni eklenmiş gibi gösteriliyor. Gerçek PR'da hata çoğunlukla değişen tek satırdadır.
- Seçimi aynı kişi (Claude) yaptı; "koddan görülebilir" yargısı öznel. Atılanlar ve nedenleri yukarıda.
- Boyut küçük (17 hata) ve kategoriler dengesiz: performans ve okunabilirlik hatası yok, çünkü gerçek hata kayıtları neredeyse hep davranış hatası.
- **Sızıntı:** bu 15 depo ve kayıtlar v5 eğitim verisine konmaz (`docs/v5-veri-plani.md` §6). Pilot kayıtları (genrss, datastore,
  slack-events-api) v5 dönüştürücüsünün geliştirilmesinde örnek olarak kullanıldı ama hiçbir modele verilmedi.
