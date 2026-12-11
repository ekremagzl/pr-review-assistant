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

Plan: `us-east-1`, tek `g4dn.xlarge` (T4 16 GB), 100 GB disk. Belgedeki ECS Fargate planı uygulanamadı:
Fargate'te ekran kartı yok, yerel model orada çalışmaz. Bu değişiklik raporda gerekçesiyle yazılacak.

1. **Kota:** EC2 → "Running On-Demand G and VT instances" en az 4 (talep 11 Aralık 2026'da gönderildi).
2. **Makine:** NVIDIA sürücüsü ve Docker'ı hazır gelen bir Ubuntu GPU imajı (AMI). Hangi AMI'nin NVIDIA Container
   Toolkit içerdiği makine açılmadan önce kontrol edilecek. Güvenlik grubu: 22 yalnızca kendi IP'den; 80 ve 443 herkese
   (Let's Encrypt 80'i, GitHub webhook'u 443'ü kullanır).
3. **Dosyalar:** repo + `.env` + `keys/` sunucuya kopyalanır (`scp`, içerik ekrana basılmaz). Sunucudaki `.env`'de:
   ```
   LLM_PROVIDER=ollama
   RAG_ENABLED=true
   PUBLIC_HOST=<ip-tireli>.sslip.io
   ```
   `LLM_MODEL` boş bırakılırsa `gpt-oss:20b` kullanılır (düşünme `low`, cevap sınırı 4096; `app/llm.py`).
4. **Başlatma:**
   ```
   docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
   ```
   İlk açılışta `ollama-pull` modelleri indirir (~14 GB); bot bu bitince başlar.
5. **GitHub App:** Webhook URL → `https://<PUBLIC_HOST>/webhook`.
6. **Kontrol:** `https://<PUBLIC_HOST>/health` → `{"ok": true}`; bir test PR'ı açıp yorumu ve paneli kontrol et.

**Maliyet:** makine yalnızca açıkken ücretlidir; iş bitince durdurulur (`aws ec2 stop-instances`). Disk durdurulunca
da ücretlidir; proje bitince silinir. Bütçe alarmı makine açılmadan önce kurulur.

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
yalnızca doğrulandı (`docker compose config`), çalıştırılmadı; ilk çalıştırma AWS'de.
