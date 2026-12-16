# PR İnceleme Asistanı — Claude için proje notları

Bu dosya her Claude Code oturumunda otomatik okunur; hangi Claude hesabıyla açılırsa açılsın projeye buradan devam edilir.
Ayrıntılı proje hafızası (kararlar, ölçüm sonuçları, danışman geri bildirimleri) `docs/proje-hafizasi/` klasöründedir.

**Kullanıcı "nerede kaldık" derse:** önce aşağıdaki "Güncel durum" bölümünü, sonra `docs/proje-hafizasi/ip3-deadline-2026-12-22.md` dosyasını oku. Bekleyen işleri sırasıyla söyle ve ilkinden başlamayı öner. Resmi iş paketi maddelerinden kayan varsa bunu da söyle (`docs/proje-hafizasi/track-work-packages.md`).

## Proje

- **Başlık:** "Yapay Zeka Destekli Kod İnceleme Asistanı: GitHub Pull Request Analizi için RAG Tabanlı Bir Yaklaşım". KTO Karatay Üniversitesi bitirme projesi.
- **Öğrenci:** Ekrem Ağzıgüzel (221450034).
- **Danışman:** Dr. Öğr. Üyesi Atakan DAŞDEMİR. "Dağdemir" yazımı yanlıştır.
- **Depo:** `ekremagzl/pr-review-assistant` (özel). Çalışma dalı: `feature/ip3-rag`.
- **İP3 teslimi:** 22 Aralık 2026 Salı.
- **Dil ve çalışma biçimi:** Türkçe konuşulur. İP2'den beri kodu Claude yazıyor ve her parçayı açıklıyor; kullanıcı test edip takip ediyor.
- **Resmi proje belgesi:** `C:\Users\ThinkPad\Downloads\Senior_Design_Proje_Tanitim_Sablonu.docx` (depoda değil). İP3 maddeleri `docs/proje-hafizasi/official-project-document.md` dosyasında.

## Sistem kısaca

- **Bot:** `app/` altında FastAPI tabanlı GitHub App. Webhook HMAC-SHA256 ile doğrulanır. İnceleme satır içi PR yorumu olarak yazılır.
- **Model:** ana model Ollama'da `gpt-oss:20b`. Karar ve kural: `docs/model-secimi.md`. Gemini yalnızca karşılaştırma için kullanılır.
- **RAG:** `app/rag/` (tree-sitter ile parçalama, `nomic-embed-text` gömmeleri, pgvector HNSW).
- **Doğrulama katmanı:** `app/validate.py`.
- **İnceleme geçmişi:** `app/history.py` (`reviews` tablosu).
- **Web paneli:**
  - API: `app/panel.py`, Bearer `PANEL_TOKEN` ile korunur.
  - Arayüz: `panel/` (React + Vite), `/panel` adresinde sunulur.
- **Paketleme:** `Dockerfile`, `docker-compose.yml`, `docker-compose.gpu.yml`, `deploy/Caddyfile`. Ayrıntı: `docs/kurulum-docker.md`.
- **Ölçümler:** `eval/` klasörü. Sonuç belgeleri:
  - `docs/dortlu-deney.md` (Gemini / gpt-oss × RAG'sız / RAG'lı)
  - `docs/model-secimi.md`
  - `docs/yeni-test-seti-plani.md`
  - Ajan deneyi: `docs/ajan-deneyi.md`, yalnızca `feature/ip3-agent` dalında. Sonuç: kurala göre eklenmedi.
- **Testler:** `.venv\Scripts\python -m pytest`. GitHub Actions: `.github/workflows/testler.yml`.

## Güncel durum (16 Aralık 2026)

**Bitenler:**
- RAG
- Model kararı (gpt-oss:20b)
- Docker ve AWS'de canlı bot (test PR #5)
- Dörtlü deney (62/62)
- GitHub Actions testleri
- Rapor (`rapor/`, 36 sayfa). Kaynakça 14 Aralık'ta internetten tek tek doğrulandı.
- **AWS oturumu (15 Aralık akşamı, evden):**
  - SSH kuralı yeni ev IPv4'üne göre güncellendi.
  - Kod 1487585 sunucuya geçirildi.
  - `PANEL_TOKEN` sunucuda üretildi (43 karakter, hiç gösterilmedi). Panel HTTPS üzerinden çalışıyor: anahtarsız/yanlış anahtar 401, doğru anahtar 200.
  - CloudWatch alarmı `pr-review-bot-durum` kuruldu (StatusCheckFailed, 3×1 dk). SNS konusu `pr-review-alarm`, kullanıcının e-postasına bağlı.
  - PR #5 yeniden incelendi: 138 sn, 4/4 hata doğru satırda, 1 tekrar bulgu elendi. Token loglama yine "okunabilirlik" kategorisinde yazıldı. Loglarda token/indirme adresi yok.
  - Makine kullanıcı tarafından durduruldu.
- **Push (15 Aralık akşamı, kullanıcı onayıyla):** `feature/ip3-rag` (bc7f08d'ye kadar) ve `feature/ip3-agent` GitHub'a gönderildi. Ana dala birleştirme yapılmadı.
- **Rapor güncellemesi:**
  - Şekil 2a/2b (panel) ve Şekil 4 (PR yorumu) eklendi: `rapor/sekil_panel_liste.png`, `sekil_panel_ayrinti.png`, `sekil_pr_yorum.png`. Görüntüler koyu temada.
  - 6.7'ye 15 Aralık testi, 5.7'ye CloudWatch alarmı eklendi.
  - `build.py`'ye şekil genişliği eklendi: `[[FIG:dosya|başlık|yüzde]]`.
- **Gerçek AWS maliyeti (16 Aralık):** Bills sayfasına göre Aralık toplamı 2,81 $ (tahmini; EC2 1,86 $, us-east-1 2,34 $, kalan 0,47 $ büyük ihtimalle KDV). Rapor 6.8'e yazıldı. Proje başındaki tahmin 15–25 $ idi.
  - Panel görüntüsü için anahtarı kullanıcı panosundan kendisi yapıştırdı. Claude anahtar girmez; anahtar `ssh … | clip` ile panoya konur.

- **Demo videosu (16 Aralık sabahı, Claude çekti):** `Demo Videosu.mp4` (2:52, 1478×838, H.264, Türkçe altyazılı; Claude in Chrome işaretleri kırpıldı) ve `Demo Videosu (kırpılmamış).mp4` proje kökünde, depoda değil.
  - Akış: açılış kartı → `reminders.py` → PR #5 kapat/aç → 8x bekleme → özet ve satır içi yorumlar → panel listesi ve ayrıntısı → kapanış kartı (dörtlü deney sonuçları, 2,81 $).
  - Bu çekimdeki inceleme: 34,9 sn, 9 bulgu → 7 yorum (4 gerçek hatanın 4'ü + 3 ek uyarı), 2 bulgu doğrulamada elendi. Isınma incelemesi 162,6 sn.
  - Kayıt betiği ve kartlar: oturum scratchpad'inde (`video/kaydedici.py`, PIL ImageGrab + OpenCV; H.264 Windows Media Foundation ile yazılıyor).
  - **v2 (kullanıcının isteğiyle):** `Demo Videosu v2.mp4` (1:23, 1920×1080, 30 fps). Değişiklikler:
    - Uzun beklemeler yalnızca durağan anlardan kesildi.
    - Eski incelemenin göründüğü 65,6–72,8. saniyeler atıldı.
    - Altyazılar "1/8 etiket + metin" biçiminde, ortalanmış ve yuvarlak köşeli kutu olarak yeniden çizildi.
    - Arkaya sentezle üretilmiş, telifsiz, çok kısık fon müziği eklendi (ortalama -27 dBFS).
    - Ses, Windows'un MediaComposition API'siyle eklendi; ffmpeg gerekmedi.
    - Betikler scratchpad'de: `video/v2/kurgu.py`, `muzik.py`, `birlestir.ps1`.

- **Rapor 1. bölüm (16 Aralık):** "kendi sunucumuzda" ifadesi "projenin kendi sunucusunda" yapıldı (raporun geri kalanı edilgen anlatımlı; birinci çoğul şahıs kalmadı). Rapor 36 sayfa, doğrulama geçti.

**Bekleyenler (sırasıyla):**

1. **İsteğe bağlı:** ekran görüntüleri açık temada yeniden çekilebilir. Bunun için makine açık olmalı; kullanıcı isterse yapılır.

**Bir sonraki AWS oturumunda:** önce SSH'yi dene. Zaman aşımı olursa ev IPv4'ü değişmiştir; kullanıcı port 22 kuralını günceller. "My IP" kullanılmaz; IPv4 /32 elle yazılır. Güncel IPv4: `curl -4 -s https://checkip.amazonaws.com`. AWS konsolu "Bad request" verirse tarayıcıda `aws.amazon.com` alt alanlarının çerezleri silinir; `amazon.com` silinmez.

**Sunum slaytları (16 Aralık, kullanıcı istedi):** `Bitirme Sunumu.pptx` proje kökünde, depoda değil. 13 slayt, konuşma notları içinde.
- Tasarım, kullanıcının beğendiği staj sunumundan (`C:\Users\ThinkPad\Desktop\Staj_Sunumu.pptx`) alındı: aynı tema, arka planlar, etiketler ve ikon stili.
- python-pptx ile üretildi; betik scratchpad'de (`slayt/yap.py`). İkonlar Windows'un Segoe Fluent Icons yazı tipinden çizildi.
- Sayılar rapordan alındı.

**Yapılmayacaklar:** danışmana e-posta yazılmaz ve önerilmez. Kullanıcı sormadan başka slayt ya da sunum işi önerilmez.

## AWS bilgileri

- **Bölge ve makine:** us-east-1, g4dn.xlarge (0,526 $/saat), instance `i-069331fdca43420ce` (pr-review-bot).
- **Adres:** Elastic IP 54.158.92.136, `PUBLIC_HOST` = `54-158-92-136.sslip.io`.
- **SSH:** `ssh -i ~/.ssh/pr-review-key.pem -o ConnectTimeout=15 ubuntu@54.158.92.136`
- **Güvenlik grubu:** 22 yalnızca ev IPv4'ü /32'ye açık; 80 ve 443 herkese açık.
- **Maliyet önlemleri:**
  - EventBridge Scheduler her gece 22:00'de (İstanbul saati) makineyi durdurur.
  - 20 $ bütçe alarmı kurulu.
  - Makine sabahları elle açılır; otomatik açma yok.
- **Kodu sunucuya geçirme** (ayrıntı `docs/kurulum-docker.md`):
  1. `git -c core.autocrlf=false archive --format=tar.gz -o kod.tar.gz feature/ip3-rag`
  2. `scp` ile `/tmp/` klasörüne gönder.
  3. `.env` ve `keys/*.pem` dosyalarını içeriklerini ekrana basmadan `scp` ile gönder, sonra `chown 10001:10001 keys`.
  4. `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build`
- **Panel:** sunucuda `PANEL_TOKEN` tanımlı değilse API 503 "Panel kapalı" döner.

## Raporu üretme

Kaynak `rapor/rapor.txt`. İşaretler:

| İşaret | Anlamı |
|---|---|
| `#! ` | 1. düzey başlık, yeni sayfadan başlar |
| `##! ` | 2. düzey başlık, yeni sayfadan başlar |
| `## ` | 2. düzey başlık |
| `TABLO: ` | tablo başlığı |
| ```` ``` ```` blokları | kod |
| `%%` | yorum |

Komutlar:

```powershell
python -I rapor\build.py "Bitirme Projesi Örnek.docx" rapor\rapor.txt rapor "Bitirme Projesi Raporu.docx"
powershell -File rapor\word_guncelle.ps1 "<tam yol>\Bitirme Projesi Raporu.docx" "<tam yol>\Bitirme Projesi Raporu.pdf" "<geçici klasör>"
```

- `word_guncelle.ps1`, Word COM ile içindekiler tablosunu günceller, PDF ve sayfa görüntülerini üretir. Hep 5 koduyla çıkar, ama çıktıları geçerlidir.
- Biçim örnek şablondan gelir: A4, 2,5 cm kenar boşluğu, Times New Roman 12, 1,5 satır aralığı, iki yana yaslı.
- Üretilen docx ve pdf depoya girmez.

## Çalışma kuralları (kullanıcının koyduğu, hep geçerli)

**Gizli bilgiler:**
- `.env` dosyası ekranda açılmaz. Anahtar, token ve parola sohbete yazılmaz.
- Sunucuda yalnızca değişken adları gösterilir.
- `.env`, `keys/*.pem` ve `~/.ssh/pr-review-key.pem` asla depoya ya da ekran görüntüsüne girmez.
- AWS hesap numarası ve ev IP adresi depodaki belgelere yazılmaz.

**Onay gerekenler:**
- Commit, push, merge ve silme yalnızca kullanıcı onaylarsa yapılır.
- İndirme yapmadan önce onay alınır.
- AWS'de fiyatı onaylanmadan hiçbir kaynak açılmaz.

**Kullanıcının kendisi yapacakları:** konsol tıklamaları, kart bilgileri, parolalar ve MFA.

**Asla merge edilmeyecek PR'lar:** PR #4 (demo) ve PR #5 (`test/aws-canli`).

**Depoya girmeyecek dosyalar:**
- Commit edilmez: `docs/sunum-notlari.md` ve `docs/ip2-teknik-soru-cevap.pdf` (kişisel notlar).
- Değiştirilmez ve commit edilmez: `Bitirme Projesi Örnek.docx` (rapor şablonu).

**Ölçümler:**
- Etiketler ve karar kuralları sonuç görüldükten sonra değiştirilmez.
- Biten ölçümler tekrarlanmaz.

**Saat:** Türkiye saati için düz `date` ya da `Get-Date` kullanılır. Git Bash'te `TZ=Europe/Istanbul` UTC verir.

**Ollama modelleri:** `pr-reviewer-7b-v1` … `v4` modellerinin bu bilgisayardaki tek kopyası Ollama'da; `ollama rm` yapılmaz.

## Depoda olmayan ama bu bilgisayarda duranlar

- **Gizli dosyalar:** `.env`, `keys/*.pem`, `~/.ssh/pr-review-key.pem`.
- **Rapor dosyaları:** `Bitirme Projesi Örnek.docx` (raporun şablonu, `build.py` buna ihtiyaç duyar) ve üretilen `Bitirme Projesi Raporu.docx` / `.pdf`.
- **Sunum:** `Bitirme Sunumu.pptx` (proje kökü).
- **Demo videoları:** `Demo Videosu v2.mp4` (güncel), `Demo Videosu.mp4`, `Demo Videosu (kırpılmamış).mp4` (proje kökü).
- **Kişisel notlar:** `docs/sunum-notlari.md`, `docs/ip2-teknik-soru-cevap.pdf`.
- **Eğitim verileri ve indirilen depolar:** `training/data_v*/` (gitignore'da).
- **Eski Claude oturum kayıtları:** `C:\Users\ThinkPad\.claude\projects\C--Users-ThinkPad-Desktop-pr-review-assistant\*.jsonl`. Bir ayrıntı burada ya da `docs/proje-hafizasi/` içinde yoksa bu kayıtlarda aranabilir.

## Hafızayı güncel tutma

Kalıcı bir karar, sonuç ya da durum değişikliği olduğunda iki yeri güncelle:
1. Bu dosyadaki "Güncel durum" bölümü.
2. `docs/proje-hafizasi/` klasöründeki ilgili dosya.

Bu değişikliklerin commit'i de diğer commit'ler gibi kullanıcı onayıyla yapılır.
