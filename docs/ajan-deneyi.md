# Ajan deneyi: iki ajanlı inceleme (İP3, 11 Aralık 2026)

Danışman (11 Aralık): "Birden fazla ajan olsa iyi olur." Kapsamı abartmamak için iki ajanla sınırlı tutuldu. Deney ayrı
dalda (`feature/ip3-agent`) yürüyor: kurala göre işe yararsa projeye eklenir, yaramazsa eklenmez ve raporda olumsuz sonuç
olarak yazılır.

## Yapı

| Ajan | Görevi | Kod |
|---|---|---|
| 1. İnceleyici | Diff'i (RAG açıksa depo bağlamıyla) okur, bulguları yazar. Mevcut inceleme; değişmedi. | `app/review.py` `review_diff` |
| 2. Doğrulayıcı | İnceleyicinin her bulgusunu koda karşı kontrol eder; kanıtı olmayanı gerekçesiyle eler. | `app/agents.py` `verify_findings` |

Akış: inceleyici → doğrulama katmanı (`app/validate.py`, biçim kontrolü) → doğrulayıcı ajan → PR yorumu.

- **Neden doğrulayıcı?** Ana modelin (gpt-oss:20b) en büyük sorunu yanlış alarm: Bölüm 1'de 47 bulgudan 28'i yanlış, Bölüm 2'de
  6 vakada 20 yanlış alarm. Doğrulayıcı doğrudan buna yönelik.
- **Sınırlar:** Doğrulayıcı yalnızca eler; bulgu eklemez ya da değiştirmez. Araç çağırma ve kod çalıştırma yok. PR içeriği
  modele girdiği için istem enjeksiyonuyla bir şey çalıştırılamasın diye bu bilinçli bir seçim.
- **Hata durumu:** Doğrulayıcı çalışmazsa (zaman aşımı, bozuk JSON) bulgular olduğu gibi yazılır. Bulgu yoksa ikinci çağrı
  yapılmaz.
- **Ayar:** `VERIFIER_ENABLED=true` (varsayılan kapalı). Aynı model iki rolde kullanılır; ayrı bir model indirilmez.
- **Bedeli:** bulgu olan her PR'da bir model çağrısı daha. Süre artar.

## Ölçüm

`eval/kaggle_agents.py` (Kaggle T4, `eval/kaggle_agents.ipynb`).

- İnceleyici **yeniden çalıştırılmaz**: gpt-oss:20b'nin 10 Aralık cevapları (`eval/kaggle_yeni_sonuc.json`) aynen alınır.
  Fark yalnızca doğrulayıcıdan gelir. "Tek ajan" sütunu dünkü sonuçların kendisidir (kontrol edildi: B1 F1 0,427, B2 RAG'lı
  27/42, B3 0,364 → 0,345).
- Doğrulayıcı, bulgusu olan 57 istemde çalışır (211 bulgu). RAG'lı istemlerde aynı bağlamı görür.
- Ayarlar ölçümdekiyle aynı: think=low, temperature 0, seed 42, num_ctx 8192.
- Bağlam hataları için dünkü elle doğrulamada **D** olan 16 hata yeniden kontrol edilir. Doğrulayıcının ±3 satırdaki
  bulgulardan bazılarını elediği hatalar `eval/rag_cases/elle_dogrulama_ajan.md` sayfasında listelenir ve elle okunur.

## Karar kuralı (sonuçlardan ÖNCE yazıldı, 11 Aralık 2026'da onaylandı)

İki ajanlı yapı projeye eklenir ve botta varsayılan açılır, eğer şunların hepsi tutarsa:

1. **Bölüm 1 F1 artar:** tek ajana göre en az +0,03.
2. **Bağlam hataları korunur:** elle doğrulanmış bağlam hatası 12/30'un (%40, 2. şart) altına düşmez.
3. **Yanlış alarm azalır:** Bölüm 2 RAG'lı yanlış alarm sayısı 20'nin altına iner.

Süre her durumda raporlanır, karara girmez. Ama ortalama süre 60 saniyeyi aşarsa bu raporda açıkça yazılır.

Kural tutmazsa kod dalda kalır, ana dala alınmaz. Sonuç raporda "denenen ve işe yaramayan yöntem" olarak yer alır.

## Sonuç (Kaggle T4, Ollama 0.40.22, 11 Aralık 2026)

Doğrulayıcı 57 istemin hepsinde geçerli cevap verdi. 211 bulgudan 65'ini eledi: Bölüm 1'de 15, Bölüm 2'de 10, Bölüm 3'te 40.
Ham sonuç `eval/kaggle_ajan_sonuc.json`; her bulgunun kararı ve gerekçesi `eval/results/ajan_dogrulayici.json`.

| | B1 F1 (P / R), TP/FP/FN | B2 RAG'lı: bulunan, bağlam (elle), FP | B3 F1 RAG'sız → RAG'lı (FP) | Ortalama süre B1 / B2 RAG'lı / B3 RAG'lı |
|---|---|---|---|---|
| Tek ajan | 0,427 (0,40 / 0,45), 19/28/23 | 27/42, 16/30, 20 | 0,364 → 0,345 (28 → 31) | 18,3 / 54,0 / 25,0 sn |
| İki ajan | 0,405 (0,47 / 0,36), 15/17/27 | 26/42, 15/30, 16 | 0,444 → 0,432 (11 → 12) | 29,5 / 72,3 / 35,0 sn |

**Kurala göre karar: eklenmez.**

| Şart | Sonuç |
|---|---|
| 1. B1 F1 en az +0,03 | ✗ 0,427 → 0,405 (−0,022) |
| 2. Bağlam hatası ≥ 12/30 | ✓ 15/30 |
| 3. B2 RAG'lı yanlış alarm < 20 | ✓ 16 |

Kod `feature/ip3-agent` dalında kalır, ana dala alınmaz.

**Rapora yazılacak gözlemler:**
- Doğrulayıcı yanlış alarmı belirgin azalttı. B1'de 28 → 17, B2 RAG'lı 20 → 16, gerçek hatalarda (B3) 31 → 12. B3'te F1 0,345 → 0,432 yükseldi.
- Bedeli doğru bulguların da elenmesi oldu: B1'de 19 doğru bulgudan 4'ü gitti. Bu yüzden B1'de recall 0,45 → 0,36 düştü ve F1 artmadı.
- Gerekçeler tutarsız. Bazı elemelerde gerekçe, bulguyu destekleyen açıklamanın neredeyse aynısı; buna rağmen karar "ele". Örnek: 04_cargo `shipments.py:41`, elle doğrulanmış doğru bir bağlam hatası. Aynı model hem yazar hem denetçi olunca kendi kararıyla çelişebiliyor.
- Süre her bölümde ~10–18 sn arttı. B2 RAG'lı ortalama 72 sn ile 60 sn hedefini aşıyor.
- Sınır: inceleyici 0.40.21, doğrulayıcı 0.40.22 ile çalıştı (Kaggle'ın kurduğu sürüm). Tek model, tek ölçüm.
- Bu sonuç görüldükten sonra istem değiştirilip aynı sette yeniden ölçülmedi; aynı sete göre ayar yapmak sonucu şişirirdi.
