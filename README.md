# pr-review-assistant

GitHub'da açılan pull request'leri yapay zeka ile otomatik inceleyen bir GitHub App. Değişiklikleri **hata riski, güvenlik, performans ve okunabilirlik** kategorilerinde inceler ve bulguları PR'a yorum olarak yazar.

KTO Karatay Üniversitesi Bilgisayar Mühendisliği bitirme projesi: *Yapay Zeka Destekli Kod İnceleme Asistanı: GitHub Pull Request Analizi için RAG Tabanlı Bir Yaklaşım.*

Mimari ayrıntılar için: [docs/architecture.md](docs/architecture.md)

## Nasıl çalışır?

1. PR açılır, güncellenir veya yeniden açılır; GitHub `/webhook` adresine istek gönderir.
2. Servis isteğin imzasını doğrular ve hemen `200` döner; inceleme arka planda başlar.
3. GitHub App olarak token alınır ve PR'ın diff'i çekilir.
4. Diff satır numaralarıyla birlikte LLM'e (Gemini) gönderilir; model bulguları JSON olarak döndürür.
5. Bulgular önem sırasına göre PR'a yorum olarak yazılır.

## Kurulum

### Gereksinimler
- Python 3.12
- Node.js (yerel geliştirmede webhook yönlendirmesi için `smee-client`)
- Bir GitHub App ve bir Gemini API anahtarı

### 1. Bağımlılıklar
```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. GitHub App
GitHub → Settings → Developer settings → GitHub Apps → New GitHub App:
- **Webhook URL:** smee kanalının adresi (bkz. 4. adım), **Webhook secret:** rastgele bir değer
- **Repository permissions:** Pull requests → *Read and write*, Contents → *Read-only*
- **Subscribe to events:** Pull request
- Bir **private key** oluşturup `keys/` klasörüne koyun ve App'i test reposuna kurun.

### 3. Ortam değişkenleri
`.env.example` dosyasını `.env` olarak kopyalayıp doldurun:

| Değişken | Açıklama |
|---|---|
| `GITHUB_APP_ID` | App ayarlarındaki App ID |
| `GITHUB_WEBHOOK_SECRET` | App'te girilen webhook secret ile aynı |
| `GITHUB_PRIVATE_KEY_PATH` | Örn. `keys/uygulama-adi.private-key.pem` |
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey |
| `LLM_MODEL` | Varsayılan `gemini-3.5-flash` |
| `LLM_THINKING_LEVEL` | Varsayılan `low` |
| `LLM_FALLBACK_MODELS` | Ana model yoğunsa sırayla denenecek modeller. Varsayılan `gemini-3.5-flash-lite,gemini-3.6-flash` |
| `LLM_TIMEOUT_SECONDS` | Her model denemesi için zaman aşımı. Varsayılan `45` |

### 4. Çalıştırma (yerel geliştirme)
İki ayrı terminalde:
```bash
uvicorn app.main:app --reload --port 8000
```
```bash
npx smee-client --url https://smee.io/<kanal> --target http://localhost:8000/webhook
```
App'in kurulu olduğu repoda bir PR açın; birkaç saniye içinde asistanın yorumu görünür.

### 5. Web paneli (inceleme geçmişi)
Bot her incelemeyi PostgreSQL'e yazar (`docker compose up -d db`); veritabanı kapalıysa inceleme yine yapılır, sadece kaydedilmez.
Panel için `.env` dosyasına uzun ve rastgele bir `PANEL_TOKEN` yazın (boşsa panel kapalıdır), sonra arayüzü derleyin:
```bash
cd panel
npm ci --ignore-scripts
npm run build
```
Uygulamayı yeniden başlatıp http://localhost:8000/panel/ adresini açın ve anahtarla girin. Arayüzü geliştirirken `npm run dev` kullanılabilir.

### 6. Docker ile (tek komut)
Bot, panel ve veritabanı birlikte: `docker compose up -d --build`. GPU'lu sunucuda model de konteynerde çalışır; ayrıntılar [docs/kurulum-docker.md](docs/kurulum-docker.md).

## Proje yapısı

```
app/
  main.py            Webhook ve inceleme akışı
  github_events.py   Webhook payload ayrıştırma
  github_client.py   GitHub App kimlik doğrulama, diff, yorum
  review.py          İnceleme motoru (şema, prompt, yorum formatı)
  llm.py             Sağlayıcıdan bağımsız LLM katmanı (Gemini)
  config.py          Ayarlar
  history.py         İnceleme geçmişi (PostgreSQL)
  panel.py           Panel API'si (/api/reviews, PANEL_TOKEN ister)
panel/               Web paneli (React + Vite)
docs/                Mimari doküman, veri seti planı
eval/                Değerlendirme scriptleri (İP2–İP3)
tests/               Testler
Dockerfile           Bot + panel imajı (docs/kurulum-docker.md)
docker-compose.yml   Bot + PostgreSQL/pgvector; docker-compose.gpu.yml: GPU'lu sunucuda Ollama + HTTPS
```

## Yol haritası

- [x] **İP1:** GitHub App, webhook, LLM ile ilk inceleme, PR'a yorum
- [ ] **İP2:** tree-sitter ile parçalama, satıra bağlı yorumlar, RAG, doğrulama katmanı, etiketli test seti
- [ ] **İP3:** Web paneli, Ollama ile yerel model, AWS kurulumu, 4 yapılandırmalı deney ve rapor

## Lisans

MIT, ayrıntılar için [LICENSE](LICENSE).
