---
name: ip3-deadline-2026-12-22
description: "İP3 teslim tarihi 2026-12-22 Salı (İP2 sunumu 2026-12-01'den 3 hafta sonra); takvim ve kayma riski"
metadata:
  type: project
---

Kullanıcı 2026-12-03'te teslimin geçen sunumdan (2026-12-01) 3 hafta sonra olduğunu söyledi: **2026-12-22 Salı**.

**Why:** İP3'te RAG'ın canlı çalışması, v5 eğitimi, 4 yapılandırmalı deney (Y1–Y4), rapor, ayrıca belgede web paneli ve AWS var. Hepsi sığmayabilir.
**How to apply:** Takvim `docs/v5-veri-plani.md` §9'da (8 Aralık pilot kapısı, 15 Aralık model dondurma). Web paneli ve AWS'nin gerekli olup olmadığı danışmana sorulacak, cevap henüz yok. Kayma olursa baştan söyle. Bkz. [[track-work-packages]], [[advisor-feedback-rag]].

**v5 pilotu (2026-12-03):** iki parquet `training/data_v5_raw/`'da (gitignore), sha256 doğrulandı; 50 kayıt seçildi (`pilot_sample.jsonl`, 36 repo). 36 repo arşivi indi (76 MB, `repos/`, açılmadı), yamaların 50/50'si arşive uyuyor, lisanslar MIT/BSD/Apache. Dönüştürme betiği `training/real_data.py` bitti: 38/50 çevrildi, bağlam getirildi, `training/data_v5_raw/pilot_inceleme.html` hazır. Sıradaki: kullanıcı sayfada 38 kaydı inceleyip `pilot_kararlar.json` verecek; öğretmen model kararı. Kullanıcı 2026-12-03'te kapıyı incelemeden önce kaynak başına %80'e sabitledi (rebench 13/16, smith 18/22), geçen kaynak görülmemiş kayıtlarla yeniden kontrol edilir. Şartlar okundu (plan §4 sonu): Gemini ve Anthropic şartları rakip model geliştirmeyi yasaklıyor, bizim duruma uygulanması belirsiz; öneri Apache-2.0 açık öğretmen (Mistral Small 3.2 24B ya da Qwen3-30B-A3B, denenmedi). Claude'un yazdığı v2–v4 şablonları da aynı soruya giriyor: danışmana sorulacak, karar çıkana kadar Claude yeni şablon yazmasın. Sonraki iş: canlı RAG testi (`RAG_ENABLED=true` satırını kullanıcı açar). SWE-rebench zayıf görünüyor. Ayrıntı: plan §4 'Dönüştürme sonucu'.

**Bekleyen AWS oturumu (13 Aralık'ta kullanıcı "sonra hepsini yapmak için sıraya ekle" dedi):** tek oturumda, makine ~1 saat açık (~0,5 $), kullanıcı makineyi başlatır:
1. Sunucuya güncel kodu geçir (httpx log düzeltmesi 37942f1).
2. Paneli aç: sunucuda uzun rastgele `PANEL_TOKEN` üret (ekranda gösterme), HTTPS'ten dene.
3. Basit CloudWatch alarmı.
4. Sunum/demo için panelin ve PR yorumlarının ekran görüntüleri.
15 Ara deneme: makine açıldı, health ok, ama kullanıcı kafedeydi (SSH kuralı ev IP'sinde) → oturum eve ertelendi. Evde önce SSH dene; zaman aşımı olursa ev IPv4'ü değişmiş olabilir, kuralı kullanıcı günceller ("My IP" kullanma). AWS konsolu "Bad request" verirse gizli pencere çözdü.
Ayrıca bekleyen: `feature/ip3-rag` push'u (kullanıcı 13 Ara "şimdilik bekle" dedi). 15 Ara sayımı: origin/feature/ip3-rag 62db8d2'de, yerelde ondan sonra 22b95aa'dan itibaren 12+ commit yalnızca bu bilgisayarda; `feature/ip3-agent` dalı (6eef194) hiç push edilmedi. Rapor kaynakları `rapor/`'da commit edildi (74ed438); üretilen docx/pdf depoya girmez. Kaynakça 14 Ara internetten doğrulandı.

**Slayt (14 Ara → 16 Ara):** 14 Ara kullanıcı "slayta gerek yok" demişti; 16 Ara kendisi istedi → `Bitirme Sunumu.pptx` (13 slayt, staj sunumu stilinde) hazırlandı. Başka slayt işi önerme. Demo videosu yapılacaklar listesinde, kullanıcı "şimdilik kalsın" dedi (AWS oturumundan sonra uygun olur; kullanıcı söyleyince başla).

**Danışmana e-posta yok (14 Ara):** kullanıcı "danışmana e-posta atmamıza gerek yok" dedi. E-posta taslağını yapılacaklar listesine koyma, önerme.

**AWS oturumu yapıldı (15 Ara akşamı, evden):** SSH kuralı yeni ev IPv4'üne güncellendi. Kod 1487585 sunucuda, `PANEL_TOKEN` sunucuda üretildi (gösterilmedi), panel HTTPS'te çalışıyor (401/401/200). CloudWatch alarmı `pr-review-bot-durum` + SNS `pr-review-alarm` (e-posta) kuruldu. PR #5 yeniden incelendi: 138 sn, 4/4, 1 tekrar elendi, loglarda token yok. Ekran görüntüleri Claude in Chrome ile alındı (koyu tema), rapora Şekil 2a/2b ve 4 olarak eklendi (36 sayfa, validate geçti). Makine durduruldu. Kalan: gerçek AWS maliyeti (16 Ara'dan sonra Billing → Bills, rapor 6.8'e yazılır), demo videosu (beklemede), push (beklemede). Panel anahtarı için yöntem: `ssh … grep PANEL_TOKEN … | clip`, kullanıcı yapıştırır; Claude anahtarı kutuya yazmaz. Konsol "Bad request" → aws.amazon.com alt alan çerezlerini sil.

**Push yapıldı (15 Ara akşamı, kullanıcı "push et"):** feature/ip3-rag 62db8d2..bc7f08d ve feature/ip3-agent (yeni dal) GitHub'da. Ana dala birleştirme yok.

**16 Ara planı (kullanıcı 15 Ara akşamı):** (1) gerçek AWS maliyetine Billing → Bills'te bakılır, rapor 6.8'e yazılır, CLAUDE.md'deki push notuyla aynı commit'te gönderilir; (2) demo videosunu Claude çeker. Kayıt aracı: OBS kurulu, Python OpenCV var, ffmpeg yok; akış ve kurallar CLAUDE.md 'Bekleyenler' 2. maddede.

**16 Ara:** Gerçek AWS maliyeti Bills'te 2,81 $ (Aralık, tahmini; EC2 1,86 $), rapor 6.8'e yazıldı. Kalan: demo videosu (Claude çekecek).

**Demo videosu çekildi (16 Ara sabah):** 'Demo Videosu.mp4' proje kökünde (2:52, altyazılı, Claude işaretleri kırpıldı; kırpılmamışı da var). Çekimdeki inceleme 34,9 sn, 7 yorum (4/4 + 3 ek uyarı). Resmi İP3 maddelerinin hepsi tamam.

**Demo videosu v2 (16 Ara):** kullanıcı istedi: beklemeler kesildi, yeni altyazı kutusu, kısık sentez fon müziği → 'Demo Videosu v2.mp4' (1:23, 1080p). İlk sürüm de duruyor.

**Rapor (16 Ara):** 1. bölümdeki 'kendi sunucumuzda' → 'projenin kendi sunucusunda' düzeltildi. Geriye yalnızca isteğe bağlı açık tema ekran görüntüleri kaldı.
