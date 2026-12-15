---
name: advisor-feedback-local-llm
description: "2026-11-10 İP1 sunumunda danışman Gemini API yaklaşımını beğenmedi; yerel LLM + fine-tuning ve Gemini'den farklılaşma istiyor"
metadata:
  type: project
---

İP1 sunumu 2026-11-10'da yapıldı (danışman: Dr. Öğr. Üyesi Atakan Daşdemir). Danışman beğenmedi. Sözleri:
- "LLM'i localde çalıştırın", "tuning" kelimesini kullandı (muhtemelen fine-tuning).
- "Gemini API kullanmışsın; adam istese bunu Gemini'ye yaptırır, neden seninkini kullansın? Nasıl farklı ve kullanılabilir olacak?"

**Why:** Orijinal belgede "model eğitimi yapılmaz" yazıyordu ve ana model Gemini API idi; danışman projenin katma değerini sorguluyor.
**How to apply:** Gemini artık ürün değil, en fazla karşılaştırma tabanı (baseline) / öğretmen. Ana model yerel (Ollama) ve ince ayarlı (QLoRA, Kaggle/Colab GPU) olmalı. Farklılaşma: kod dışarı çıkmaz (gizlilik), sıfır maliyet/limit yok, repo bağlamı (RAG), statik analizle doğrulanmış bulgular, geri bildirimle özelleşme. Donanım: Ryzen 7 4750U, 16 GB RAM, harici GPU yok → yerelde küçük modeller (1.5B–7B, quantize) çalışır, eğitim bulutta. Bkz. [[mentor-mode-no-code]] — İP2'de kod modu kullanıcıya sorulmalı.

**Netleşenler (2026-11-11):** "Tuning" = fine-tuning (kullanıcı teyit etti). Okulda kullanılabilecek GPU yok → eğitim Kaggle/Colab ücretsiz GPU'da. İP2 teslim tarihi 2026-12-01 (sunumdan 3 hafta sonra). Gemini'nin baseline olarak kalıp kalmayacağı ve AWS/web panelinin gerekip gerekmediği danışmana henüz sorulmadı.

**Yerel model ölçümü (2026-11-11, Ollama, Q4, bu laptop):** üretim hızı 1.5B 15.1 / 3B 8.1 / 7B 3.8 tok/sn; demo dosyası (8 hata) incelemesi 1.5B 49 sn ~2-3/8, 3B 175 sn 0/8 (tekrar döngüsü), 7B 190 sn 4/8 uydurmasız; Gemini 7/8. Kullanıcı ince ayara **7B (Qwen2.5-Coder-7B-Instruct)** ile başlamayı seçti; 3B/1.5B sonra aynı hatla denenebilir.

**İP2 durumu (2026-11-28):** Sunum 2026-12-01 Salı. Dal `feature/ip2-local-finetune` (henüz commit yok). Test seti eval/ (10 PR, 33 hata; 15'i eğitimde görülmeyen tür — bu türler eğitime ASLA eklenmemeli). Sonuçlar (F1): A Gemini %87 (çoğu yanıt flash-lite'tan, yoğunluk), B ham 7B %34 (41 yanlış alarm), C1 v1 ince ayar %52 (precision %92, FP 1, 5x hızlı, ama görülmeyen türlerde recall %13 → aşırı uyum). v2 (65 tür/3000 örnek/lr 1e-4) eğitildi, Ollama'da `pr-reviewer-7b-v2` (training/Modelfile.v2). C2: F1 %60, precision %100, FP 0, recall %42 (görülen %56 / görülmeyen %27), 71 sn. Kök neden: eğitim örneklerinde en fazla 3 bulgu var (0:766, 1:1061, 2:774, 3:249), test PR'larında 3–8 hata → model az bulgu yazıyor; v3 (2026-11-29, örnek başına 0–9 hata, `pr-reviewer-7b-v3`, training/Modelfile.v3): F1 yine %60, precision %88, görülen %78 ama görülmeyen %7 → daha çok şablon tekrarı = daha çok ezber. Sonuç: darboğaz bulgu sayısı değil, sentetik şablon verisinin kapalı tür listesi; C2 dengeli model (demo için). İP3: gerçek/çeşitli veri (Gemini öğretmen ile damıtma), statik analiz hibriti. Sonra: bot canlı demo (yerel model), İP2 raporu, slaytlar. Danışmana sorulacaklar: Gemini baseline, AWS/panel, RAG'ın İP3'e kayması.
