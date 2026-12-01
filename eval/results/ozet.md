# Sonuçların özeti (İP2)

Aynı test seti: 10 PR, 33 gerçek hata (18'i eğitimde görülen türde, 15'i **hiç görülmeyen** türde), 2 hatasız PR.
Bir bulgu, gerçek hatayla **satır ±3 içinde ve aynı kategorideyse** doğru sayılır.

| | Sistem | Nerede | F1 | Precision | Recall | Yanlış alarm | Görülmeyen tür recall | Süre / PR |
|---|---|---|---|---|---|---|---|---|
| A | Gemini 3.5 Flash | Bulut (kod dışarı gider) | **%87** | %96 | %79 | 1 | %80 | 31 sn |
| B | Qwen2.5-Coder-7B, ham | Yerel | %34 | %27 | %45 | **41** | %53 | 280 sn |
| C1 | B + ince ayar v1 | Yerel | %52 | %92 | %36 | 1 | %13 | 57 sn |
| **C2** | **B + ince ayar v2 (ana model)** | **Yerel** | **%60** | **%100** | %42 | **0** | %27 | **71 sn** |
| C3 | B + ince ayar v3 (deney) | Yerel | %60 | %88 | %45 | 2 | %7 | 76 sn |

**Okuma:**
- İnce ayar, ham modelin yanlış alarmlarını **41'den 0'a** indirdi. Hatasız iki PR'da ham model 12 gereksiz yorum yazdı, C2 hiç yazmadı. C2 ham modelden yaklaşık **4 kat hızlı**, çünkü gereksiz bulgu yazmıyor.
- Gemini'ye göre kapsam (recall) düşük: kalan fark, eğitimde hiç görülmeyen hata türlerinde. Sebebi, eğitim verisinin şablonlardan üretilmiş sentetik veri olması (İP3'te gerçek veriyle giderilecek).
- C3 (örnek başına daha fazla hata) görülen türlerde %78'e çıktı ama görülmeyen türlerde %7'ye düştü: şablonları daha çok tekrar etmek ezberi artırdı.
- Doğrulama katmanı ham modelde yanlış alarmı 41'den 30'a indirdi; hiçbir modelde doğru bulgu kaybettirmedi.

Ayrıntılı tablolar (kategori ve PR bazında): [report.md](report.md) · Yöntem ve sınırlılıklar: [../README.md](../README.md)
Süreler bu laptopta ölçüldü (Ryzen 7 4750U, ekran kartı yok, 16 GB RAM).
