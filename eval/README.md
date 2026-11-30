# Değerlendirme (eval/)

Bu klasör, PR inceleme modellerini **aynı test setiyle, aynı kurallarla** karşılaştırmak içindir.
Bot ile aynı kodu (`app.review.review_diff`) çağırır. Yani ölçülen şey, GitHub'da çalışan botun gerçek davranışıdır.

## Karşılaştırılan sistemler

| Kod | Sistem | Nerede çalışır |
|---|---|---|
| A | Gemini 3.5 Flash (API, `thinking=low`) | Google sunucuları (kod dışarı gider) |
| B | Qwen2.5-Coder-7B-Instruct, ham (Q4_K_M) | Yerel, Ollama |
| C1 | B + QLoRA ince ayar v1 (23 hata türü, 2000 örnek) | Yerel, Ollama |
| C2 | B + QLoRA ince ayar v2 (65 hata türü, 3000 örnek, örnek başına 0-3 hata) | Yerel, Ollama |
| C3 | B + QLoRA ince ayar v3 (v2 ile aynı, örnek başına 0-9 hata) | Yerel, Ollama |

Bütün sistemler aynı sistem promptunu, aynı satır numaralı diff biçimini ve aynı JSON şemasını kullanır.
Yerel modellerde `temperature=0, seed=42` ayarlanır; aynı girdiye her seferinde aynı cevap gelir.

## Test seti

`cases/` altında 10 PR var: 33 gerçek hata ve 1 tartışmalı satır.

- **18 hata, eğitimde görülen türde.** Aynı hata türü eğitim şablonlarında var, ama kod farklı yazılmış.
- **15 hata, eğitimde HİÇ görülmeyen türde (ood).** Path traversal, eksik admin yetki kontrolü, kart numarası loglama, timeout'suz istek, JWT imza doğrulamasının kapatılması, `random` ile güvenlik token'ı, `is` ile string karşılaştırma, döngüde listeden silme, lambda geç bağlama, kullanılmayan `strip()` sonucu, tam sayı bölmesi, `assert` ile doğrulama, para yuvarlama, listede üyelik araması, başarısız cevapta KeyError.
  Bu türler eğitim verisine bilerek eklenmedi. İnce ayarın ezber mi yaptığını, genelleme mi yaptığını bu grup gösterir.
- **2 PR hatasız.** Yanlış alarm ölçümü için.
- 7'si yeni dosya, 3'ü mevcut dosyada değişiklik.

Her PR bir klasördür. `after.py` içinde hatalı satırlar `# BUG(kategori)` veya `# BUG(kategori, ood)` ile işaretlidir.
`build_testset.py` bu işaretleri siler, before/after farkından gerçek bir git diff'i üretir
(`cases/*/pr.diff`) ve doğru cevapları `testset.json`'a yazar. Model işaretleri hiçbir zaman görmez.

## Puanlama kuralı (`score.py`)

Bir bulgu, gerçek bir hatayla **satır ±3 içinde ve aynı kategoride** ise doğru sayılır.
Kategori şartı olmadan aynı bölgedeki ilgisiz bir yorum da "bulundu" sayılırdı.
Her hata en fazla bir bulguyla eşleşir; aynı hatayı iki kez yazmak 1 doğru + 1 yanlış alarm sayılır.

| Ölçüt | Anlamı |
|---|---|
| Precision = TP / (TP + FP) | Yazdığı bulguların ne kadarı gerçek hata ("güvenilirlik") |
| Recall = TP / (TP + FN) | Gerçek hataların ne kadarını buldu ("kapsam") |
| F1 | İkisinin harmonik ortalaması |
| Recall (görülen / görülmeyen) | Genelleme ölçüsü |
| Hatasız PR'larda yanlış alarm | Gereksiz yorum eğilimi |

## Çalıştırma

```powershell
python eval/build_testset.py
python eval/run_eval.py --provider gemini --name A_gemini --pause 4
python eval/run_eval.py --provider ollama --model qwen2.5-coder:7b --name B_base_7b
python eval/run_eval.py --provider ollama --model pr-reviewer-7b --name C1_finetuned_v1
python eval/run_eval.py --provider ollama --model pr-reviewer-7b-v2 --name C2_finetuned_v2
python eval/run_eval.py --provider ollama --model pr-reviewer-7b-v3 --name C3_finetuned_v3
python eval/score.py eval/results/A_gemini.json eval/results/B_base_7b.json eval/results/C1_finetuned_v1.json eval/results/C2_finetuned_v2.json eval/results/C3_finetuned_v3.json
```

`score.py --validate` her modelin yanına, bulguları botun doğrulama katmanından (`app/validate.py`) geçmiş
halini de ekler. Modeller yeniden çalıştırılmaz; kayıtlı bulgulara botun yaptığı eleme uygulanır.
Katman diff'te olmayan dosya/satıra yazılan ve aynı satırda aynı kategoride tekrar eden bulguları eler.
Ham 7B'de yanlış alarmı 41'den 30'a indirir; hiçbir modelde doğru bulgu kaybettirmez.

`run_eval.py` her PR'dan sonra sonucu kaydeder. Yarıda kesilirse aynı komut kaldığı yerden devam eder.
Yerel modellerde `OLLAMA_TIMEOUT_SECONDS=1000` önerilir; ham 7B bazı PR'larda bu laptopta 10 dakikayı aşıyor.

## Sınırlılıklar

- **Test seti küçük.** 10 PR / 33 hata, yüzdelerde birkaç puanlık fark tek bir hataya karşılık gelir.
- **Test setini proje ekibi yazdı.** Gerçek açık kaynak PR'lardan oluşan bir set İP3'te planlanıyor.
- **Eğitim verisi sentetiktir** (şablon + gerçek temiz fonksiyonlar).
- v2'de mevcut türlere eklenen farklı yazımlar (sha1, `%` ile SQL vb.) v1'in test setinde kaçırdıklarına bakılarak seçildi.
  Bu yüzden v2'nin **görülen türlerdeki** sonucu iyimserdir. **Görülmeyen türler** grubuna dokunulmadı; genelleme ölçüsü geçerlidir.
- v3'teki değişiklik (örnek başına hata sayısı) v2'nin test sonuçlarına bakılarak yapıldı. Bu bir dağılım
  değişikliğidir, test setindeki hiçbir kod ya da hata türü eğitime eklenmedi.
- Görülmeyen tür grubu 15 hatadır; %7 ile %27 arasındaki fark 1 ile 4 hata arasındaki farktır.
- A ölçümünde Gemini'nin ana modeli yoğundu. 10 PR'ın 9'unu yedek model `gemini-3.5-flash-lite` cevapladı
  (`results/A_gemini.json` içinde `model_used` alanı).
- Süreler bu laptopta (Ryzen 7 4750U, GPU yok, 16 GB RAM) ölçüldü. GPU'lu bir sunucuda yerel modeller çok daha hızlı çalışır.
