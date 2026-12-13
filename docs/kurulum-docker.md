# Docker ile kurulum

Sistem üç parçadan oluşur: **bot** (FastAPI + web paneli, tek imaj), **veritabanı** (PostgreSQL + pgvector) ve
**model** (Ollama). Gizli dosyalar (`.env`, `keys/*.pem`) imaja girmez; çalışırken `docker-compose.yml` verir.

| Dosya | Ne yapar |
|---|---|
| `Dockerfile` | Önce paneli derler (Node), sonra botu kurar (Python 3.12). Bot root olmayan kullanıcıyla çalışır. |
| `docker-compose.yml` | Bot + veritabanı. Model bilgisayardaki Ollama'dan kullanılır. |
| `docker-compose.gpu.yml` | GPU'lu sunucu için ek: Ollama konteyneri (0.40.21, ölçümdeki sürüm), modellerin indirilmesi, HTTPS (Caddy). |
| `deploy/Caddyfile` | Dışarıya yalnızca `/webhook`, `/panel`, `/api`, `/health` açılır. |

Konteynerde `.env`'deki `POSTGRES_HOST` ve `OLLAMA_BASE_URL` geçersiz olduğu için compose bunları kendisi verir.
Veritabanı ve botun 8000 portu yalnızca makinenin kendisinden erişilebilir (`127.0.0.1`).

## Dizüstünde

Docker Desktop açık olmalı. `.env` ve `keys/` her zamanki yerinde.

```
docker compose up -d --build
docker compose ps
```

- Panel: http://localhost:8000/panel/
- Webhook yönlendirmesi önceki gibi: `npx smee-client --url https://smee.io/<kanal> --target http://localhost:8000/webhook`
- Model: `.env`'de `LLM_PROVIDER=ollama` ise Windows'taki Ollama kullanılır (`host.docker.internal`). Bu dizüstünde
  yalnızca 7B modeller çalışır; `gpt-oss:20b` 16 GB ekran kartı ister (`docs/model-secimi.md`).
- Durdurmak: `docker compose down` (veritabanı verisi `pgdata` biriminde kalır).

## GPU'lu sunucuda (AWS)

Kuruldu: 11 Aralık 2026, `us-east-1`, tek `g4dn.xlarge` (Tesla T4 15 GB, 4 vCPU, 16 GB bellek), 100 GB gp3 disk.
Belgedeki ECS Fargate planı uygulanamadı: Fargate'te ekran kartı yok, yerel model orada çalışmaz. Raporda
gerekçesiyle yazılacak.

### Maliyet ve güvenlik önlemleri (makineden önce)

- **Fiyat** (AWS fiyat dosyası, 11 Aralık 2026): `g4dn.xlarge` 0,526 $/saat. Karşılaştırma: `g6.xlarge` 0,805,
  `g5.xlarge` 1,006. Ek olarak disk (100 GB gp3, ayda ~8 $) ve sabit IP (0,005 $/saat, makine kapalıyken de) ücretli.
- **Kota:** EC2 → Service Quotas → "Running On-Demand G and VT instances" 0'dı. 4'e çıkarma talebi aynı gün onaylandı.
- **Bütçe alarmı:** AWS Budgets, aylık 20 $; gerçek harcama %50, %80, %100 ve tahmini %100'de e-posta.
  - Alarm harcamayı durdurmaz, yalnızca haber verir.
  - 30 Eylül 2026'dan sonra eklenen alıcı e-postası doğrulanmadan bildirim gelmez.
- **Gece durdurma:** EventBridge Scheduler, `cron(0 22 * * ? *)`, saat dilimi Europe/Istanbul, hedef EC2
  `StopInstances` (yalnızca bu makinenin kimliği).
  - "All APIs" hedefinde konsol rolü kendisi oluşturamıyor; rol elle oluşturuldu.
  - Güven ilişkisi: `scheduler.amazonaws.com`, `aws:SourceAccount` koşuluyla.
  - İzin: yalnızca bu makinede `ec2:StopInstances`.
- **Açma:** otomatik değil. Gereken gün EC2 konsolunda Instance state → Start. Konteynerler `restart: unless-stopped`
  ile kendiliğinden kalkar; modeller diskte durduğu için yeniden inmez.

### Makine

- **İmaj:** "Deep Learning Base AMI with Single CUDA (Ubuntu 24.04)", x86, sağlayıcı Amazon. Hazır gelenler:
  - NVIDIA sürücüsü 620.70.10
  - Docker 29.10.2 ve Compose v5.8.1
  - NVIDIA Container Toolkit 1.20.2; Docker'da `nvidia` çalışma ortamı kayıtlı
  - `ubuntu` kullanıcısı `docker` grubunda

  Ek kurulum gerekmedi.
- **Ağ:** sabit IP (Elastic IP) makineye bağlı. Durdurup açınca adres değişmez, `PUBLIC_HOST` ve webhook adresi de
  değişmez.
- **Güvenlik grubu:** 80 ve 443 herkese açık (Let's Encrypt 80'i, GitHub webhook'u 443'ü kullanır). 22 yalnızca
  geliştiricinin IPv4 adresinden (`x.x.x.x/32`).
  - **Dikkat:** konsoldaki "My IP" seçeneği tarayıcının IPv6 adresini alıp `/32` IPv6 kuralı yazdı. Sunucuda IPv6
    olmadığından SSH zaman aşımına uğradı; üstelik IPv6'da `/32` servis sağlayıcının neredeyse bütün bloğu demek.
  - Kural silinip IPv4 adresiyle yeniden eklendi. Var olan bir IPv6 kuralı IPv4'e çevrilemiyor.
  - Ev internetinde IP değişirse bu kural güncellenir.

### Kurulum adımları

1. **Kod:** commit'lenmiş hali, Windows satır sonları karışmasın diye LF ile arşivlenir ve kopyalanır:
   ```
   git -c core.autocrlf=false archive --format=tar.gz -o kod.tar.gz <dal>
   scp -i ~/.ssh/<anahtar>.pem kod.tar.gz ubuntu@<ip>:/tmp/
   ```
2. **Gizli dosyalar:** `.env` ve `keys/*.pem` `scp` ile kopyalanır, içerikleri ekrana basılmaz.
   - Anahtar konteynerde uid 10001 (`bot`) ile okunur. Klasör ve dosya ona verilmezse bot açılırken
     `PermissionError` verip sürekli yeniden başlar:
     ```
     sudo chown 10001:10001 keys keys/*.pem && sudo chmod 500 keys && sudo chmod 400 keys/*.pem
     chmod 600 .env
     ```
3. **Sunucudaki `.env`:**
   ```
   LLM_PROVIDER=ollama
   RAG_ENABLED=true
   PUBLIC_HOST=<ip-tireli>.sslip.io
   ```
   - `LLM_MODEL` boş bırakılırsa `gpt-oss:20b` kullanılır (düşünme `low`, cevap sınırı 4096; `app/llm.py`).
   - **Dikkat:** Windows'ta yazılmış `.env` satır sonu karakteriyle bitmeyebilir. Sona satır eklerken
     (`echo ... >> .env`) yeni değişken son satıra yapışır ve önceki değerin bir parçası olur. Önce `sed -i 's/\r$//' .env`,
     sonra eklenen satırlar ayrı satırda mı diye kontrol edilir.
4. **Başlatma:**
   ```
   docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
   ```
   İlk açılışta `ollama-pull` modelleri indirir (13 GB + 274 MB, ~130 MB/sn, birkaç dakika). Bot bu bitince başlar.
   Caddy sertifikayı Let's Encrypt'ten saniyeler içinde aldı.
5. **GitHub App:** Webhook URL → `https://<PUBLIC_HOST>/webhook` (sır değişmez).
6. **Kontrol:** `https://<PUBLIC_HOST>/health` → `{"ok": true}`; bir test PR'ı açılır.

### İlk canlı test (11 Aralık 2026)

Test PR'ı: `test/aws-canli` dalı, bilerek dört hata içeren tek dosya; birleştirilmeyecek.

| | Sonuç |
|---|---|
| Bulunan hata | 4/4, doğru satırda |
| Bulunan hatalar | await edilmeyen çağrı, ters argüman sırası (fonksiyon tanımı RAG ile geldi), boş listede bölme, loglanan token |
| Kategori hatası | token loglama "okunabilirlik" yazıldı, "güvenlik" olmalıydı |
| RAG | 7 dosya, 31 parça indekslendi (ilk seferde 88,6 sn); bağlam 7 parça, ~1400 token |
| Süre, ilk inceleme | 362 sn: model diskten ilk kez yüklendi + indeksleme |
| Süre, ikinci inceleme | **36 sn** (indeks hazır, model bellekte); hedef 60 sn'nin altında |
| Model | `gpt-oss:20b` tamamen GPU'da (12 GB), üretim hızı ~45 token/sn |

- **Not:** makine her açıldığında ilk inceleme yavaş olur. Demodan önce bir ısınma PR'ı açılmalı.

**Gözlemler:**
- Makine açılır açılmaz internet tarayıcıları `/api/...` adreslerini denedi; hepsi 404 aldı. Panel açılacaksa
  `PANEL_TOKEN` uzun ve rastgele olmalı.
- `httpx` logları, GitHub'ın repo arşivi için verdiği kısa ömürlü indirme bağlantısını yazıyor. Bağlantı dakikalar
  içinde geçersiz olur ama loga düşmemesi daha iyi. **Düzeltildi (13 Aralık):** `httpx` logları WARNING seviyesine
  çekildi (`app/main.py`).

## Dizüstü denemesi (11 Aralık 2026)

Docker 29.10.1, `docker compose up -d --build`. İmaj 304 MB; bağımlılıklarda bilinen açık yok (npm: 0).

| Kontrol | Sonuç |
|---|---|
| Bot ve veritabanı sağlık kontrolü | ikisi de `healthy` |
| `/health` | `{"ok": true}` |
| `/panel/` | 200 |
| Webhook, yanlış imza | 401 |
| Panel API, anahtarsız | 503 (`.env`'de `PANEL_TOKEN` boş, panel kapalı; beklenen davranış) |
| Panel API, geçici anahtarla, gerçek veritabanına | 200, yanlış anahtarla 401 |
| Veritabanı ve RAG deposu (pgvector) bağlantısı | bağlandı |
| Konteynerden Windows'taki Ollama | ulaşıldı (0.40.21) |
| Konteyner kullanıcısı / `keys/` | `bot` (root değil) / salt okunur; imajda `.env` yok |

Denenmeyenler: model çalıştırılmadı (dizüstünde model çalıştırılmıyor), gerçek bir PR incelenmedi, `docker-compose.gpu.yml`
o gün yalnızca doğrulandı (`docker compose config`); ilk çalıştırması AWS'de yapıldı (yukarıda).
