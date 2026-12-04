# Yeni test seti, Bölüm 1: diff'ten görülen hatalar (4 Aralık 2026)

Plan: `docs/yeni-test-seti-plani.md`. Model seçiminde 1. şart (F1 en az 0,65, RAG'sız) bu sette ölçülür.

- **20 PR, 42 hata, 4'ü hatasız PR.** Dört gerçek açık kaynak deposundan 5'er PR: `pudo/dataset` (MIT), `oauthlib/oauthlib` (BSD-3),
  `dandi/dandi-cli` (Apache-2.0), `flyingcircusio/batou` (BSD-2). Lisanslar: `THIRD_PARTY_LICENSES.md`.
- `before.py` deponun o commit'teki gerçek dosyasıdır (`extract_before.py` arşivden yalnızca metin olarak okur; arşivdeki kod
  çalıştırılmaz). `after.py` gerçekçi bir değişiklik ve içine bilerek eklenmiş hatalardır.
- Kategoriler (alternatifler dahil): hata riski 25, güvenlik 13, performans 10, okunabilirlik 3.
- Hata türleri İP2 setindeki 33 hatadan farklıdır (ör. son parçanın yield edilmemesi, `pop(0)` döngüsü, tanım anında hesaplanan varsayılan,
  `list.sort()` sonucunun atanması, alt dize ile host/özet kontrolü, fail-open zaman damgası, `split` sınırı, süzgeçsiz `tarfile.extractall`,
  `eval`, sandbox'sız şablon, `bool("false")`, metinle sürüm karşılaştırma, mutlak yolla `os.path.join`).
- Her hatanın açıklaması `notes.json`'da. Etiketler hiçbir model çalıştırılmadan yazıldı ve sonradan değiştirilmez.
- Bu set çalıştırılarak değil okunarak doğrulandı: hatalar diff'te görülür ve arşivdeki kod kurallarımız gereği çalıştırılmaz.

Diff ve cevap dosyası:
```
python eval/build_testset.py --cases eval/cases_v2 --out eval/testset_v2.json
```

**Sınırlılıklar:** Hataları proje ekibi ekledi (gerçek hatalar Bölüm 3'te). Okunabilirlik hatası az (3), çünkü bu kategoride neyin hata
sayılacağı tartışmalıdır. Gerçek dosyalarda başka sorunlar da olabilir; doğrulama katmanı diff dışındaki satırlara yazılan bulguları zaten eler.
Bu dört depo ve dosyaları v5 eğitim verisine konmaz.
