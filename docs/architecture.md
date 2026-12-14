# Mimari Doküman

**Proje:** Yapay Zeka Destekli Kod İnceleme Asistanı: GitHub Pull Request Analizi için RAG Tabanlı Bir Yaklaşım
**Hazırlayan:** Ekrem Ağzıgüzel (221450034) · **Danışman:** Dr. Öğr. Üyesi Atakan Daşdemir
**Sürüm:** İş Paketi 1 sonu · Kasım 2026

---

## 1. Amaç ve kapsam

Asistan, GitHub'da açılan pull request'leri (PR) otomatik inceler ve hata riski, güvenlik, performans ve okunabilirlik kategorilerinde bulgular yazar. Depo bağlamı RAG ile LLM'e verilerek yorum doğruluğunun artırılması ve bu etkinin deneysel olarak ölçülmesi hedeflenir.

| Kapsam içi | Kapsam dışı |
|---|---|
| Python dili | Birden fazla dil desteği |
| GitHub App olarak çalışma | GitLab / Bitbucket |
| En fazla 500 satır değişiklik içeren PR'lar | Kodu otomatik düzeltme |
| 4 inceleme kategorisi | Sıfırdan model eğitimi |
| Web paneli, AWS üzerinde çalışma | |

## 2. Sistem bileşenleri

```mermaid
flowchart LR
    GH[GitHub<br/>Pull Request] -- webhook --> WH

    subgraph API["FastAPI servisi"]
        WH[Webhook<br/>app/main.py] --> GC[GitHub istemcisi<br/>app/github_client.py]
        WH --> ENG[İnceleme motoru<br/>app/review.py]
        ENG --> LLM[LLM katmanı<br/>app/llm.py]
    end

    GC -- "token, diff, yorum" --> GH
    LLM --> GEM[Gemini API]
    LLM -.-> OLL[Ollama<br/>yerel model]
    ENG -.-> RAG[(PostgreSQL<br/>+ pgvector)]
    ENG -.-> TS[tree-sitter<br/>parçalama]
    DB[(Veritabanı)] -.-> PANEL[Web paneli<br/>React + Vite]
    WH -.-> DB

    classDef planned stroke-dasharray: 5 5
    class OLL,RAG,TS,PANEL,DB planned
```

Düz çizgiler **İP1'de çalışan**, kesikli çizgiler **planlanan** bileşenlerdir (İP2: tree-sitter, RAG; İP3: Ollama, veritabanı kaydı, web paneli, AWS).

**Temel tasarım kararı:** İnceleme motoru (`app/review.py`) GitHub'dan bağımsızdır. Girdisi bir diff, çıktısı bulgu listesidir. Böylece hem webhook hem de değerlendirme scriptleri (`eval/`) aynı motoru çağırır; deneyler GitHub'a PR açmadan, veri setindeki diff'ler üzerinde çalıştırılabilir.

## 3. İstek akışı

```mermaid
sequenceDiagram
    autonumber
    participant G as GitHub
    participant W as Webhook (FastAPI)
    participant E as İnceleme motoru
    participant L as LLM (Gemini)

    G->>W: POST /webhook (pull_request: opened / synchronize / reopened)
    W->>W: HMAC-SHA256 imza doğrulama
    W-->>G: 200 OK (inceleme arka plana alındı)
    Note over W: GitHub 10 sn içinde cevap bekler;<br/>inceleme cevaptan sonra çalışır
    W->>G: JWT ile installation token iste
    G-->>W: token (1 saat geçerli)
    W->>G: PR diff'ini çek
    G-->>W: unified diff
    W->>E: review_diff(diff)
    E->>E: Diff'e satır numaralarını ekle
    E->>L: system prompt + diff, JSON şeması
    L-->>E: bulgular (JSON)
    E-->>W: ReviewResult
    W->>G: PR'a Markdown yorum yaz
```

## 4. Modül yapısı

| Modül | Sorumluluk |
|---|---|
| `app/main.py` | Webhook endpoint'i, imza doğrulama, olay filtreleme, arka planda inceleme akışı |
| `app/github_events.py` | Webhook payload'ından `PullRequestEvent` çıkarma |
| `app/github_client.py` | GitHub App kimlik doğrulama (JWT → installation token), diff çekme, yorum yazma |
| `app/review.py` | İnceleme motoru: bulgu şeması, diff ayrıştırma, prompt, yorum formatı |
| `app/llm.py` | Sağlayıcıdan bağımsız LLM arayüzü (`generate_json`) ve Gemini istemcisi |
| `app/config.py` | `.env` ayarlarının tek noktadan okunması ve doğrulanması |

## 5. İnceleme motoru: beş aşama

| # | Aşama | Durum | Açıklama |
|---|---|---|---|
| 1 | Diff ayrıştırma | ✅ İP1 | Her satıra yeni dosyadaki satır numarası eklenir; LLM satır numarasını hesaplamak zorunda kalmaz |
| 2 | Fonksiyon bazlı parçalama | ⏳ İP2 | tree-sitter ile değişen fonksiyonların tamamı çıkarılır |
| 3 | RAG ile bağlam getirme | ⏳ İP2 | Yapısal getirme (değişen fonksiyonu çağıran / çağrılan kod) + vektör benzerliği (pgvector) |
| 4 | LLM analizi | ✅ İP1 | Structured output ile şemaya uygun JSON bulgular |
| 5 | Doğrulama ve filtreleme | ⏳ İP2 | Diff dışı satırları, tekrarları ve düşük güvenli bulguları eleme |

## 6. Bulgu şeması

LLM çıktısı ve veri setindeki doğru cevaplar **aynı alanları** kullanır; değerlendirme bu alanlar üzerinden eşleştirme yapar.

```json
{
  "summary": "PR'ın genel değerlendirmesi",
  "findings": [
    {
      "file": "samples/user_service.py",
      "line": 11,
      "category": "security",
      "severity": "high",
      "title": "SQL Injection açığı",
      "explanation": "Kullanıcı girdisi doğrudan SQL sorgusuna ekleniyor.",
      "suggestion": "Parametreli sorgu kullanın."
    }
  ]
}
```

| Alan | Değerler |
|---|---|
| `category` | `bug_risk`, `security`, `performance`, `readability` |
| `severity` | `high`, `medium`, `low` |

## 7. LLM katmanı ve yapılandırma

İnceleme motoru yalnızca `LLMClient.generate_json(system, prompt, schema)` arayüzünü bilir. Sağlayıcı ve model `.env` üzerinden seçilir:

| Ayar | Varsayılan | Açıklama |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | İP3'te `ollama` eklenecek |
| `LLM_MODEL` | `gemini-3.5-flash` | |
| `LLM_THINKING_LEVEL` | `low` | `minimal` / `low` / `medium` / `high` |
| `LLM_FALLBACK_MODELS` | `gemini-3.5-flash-lite,gemini-3.6-flash` | Ana model yoğunsa sırayla denenen yedekler |
| `LLM_TIMEOUT_SECONDS` | `45` | Her model denemesi için zaman aşımı |
| `GEMINI_API_KEY` | — | Google AI Studio anahtarı |

**Yedek model zinciri:** Ücretsiz katmanda modeller yoğunken `503` veya `504` dönebiliyor ya da cevap vermeden bekletebiliyor. İstemci modelleri sırayla dener; bir model hata verir veya zaman aşımına uğrarsa sıradakine geçer. Yorumda incelemeyi gerçekte yapan model yazar. Hiçbir model cevap vermezse PR'a kısa bir bilgi notu yazılır. Ölçüm (9 Kasım): ana model 503 verdiğinde `3.5-flash-lite` devreye girdi ve 8 bilinen hatanın 6'sını doğru satırda buldu (toplam 35 sn).

**Model seçimi (İP1 ölçümü):** Aynı test PR'ında `gemini-3.8-flash` 92 sn sürdü ve ücretsiz katmanda sık sık `503 UNAVAILABLE` verdi. `gemini-3.5-flash` (thinking=low) aynı 7 bulguyu aynı satırlarda 6–10 sn'de buldu. Varsayılan bu nedenle 3.5-flash'tır.

## 8. Deney tasarımı

**Dört yapılandırma:**

| | RAG'sız | RAG'lı |
|---|---|---|
| **API modeli** (Gemini) | Y1 | Y2 |
| **Yerel model** (Ollama, `gpt-oss:20b`; planda Qwen2.5-Coder) | Y3 | Y4 |

Sonuçlar: `docs/dortlu-deney.md` (14 Aralık 2026).

**Veri seti:** 3–5 açık kaynak Python deposundan 40–50 PR, içlerine bilerek eklenmiş ~100 hata. Her PR için diff ve doğru cevap JSON'u:

```json
{
  "pr_id": "arrow-001",
  "repo": "arrow-py/arrow",
  "base_commit": "<sha>",
  "bugs": [
    {
      "file": "arrow/arrow.py",
      "line": 123,
      "category": "bug_risk",
      "severity": "high",
      "description": "Saat dilimi dönüşümünde DST durumu ele alınmıyor",
      "needs_context": true
    }
  ]
}
```

`needs_context: true`, hatanın ancak başka dosyalara bakılarak anlaşılabildiğini belirtir. RAG'ın etkisi özellikle bu alt kümede ölçülür.

**Eşleştirme kuralı (önerilen):** Bir bulgu, aynı dosyada ve doğru cevaptaki satıra en fazla ±3 satır uzaklıktaysa "doğru" sayılır. Kategori eşleşmesi ayrıca raporlanır.

**Metrikler ve hedefler:**

| Metrik | Hedef |
|---|---|
| Precision | ≥ %70 |
| Recall | ≥ %60 |
| F1 | ≥ 0,65 |
| RAG'lı – RAG'sız F1 farkı | ≥ 10 puan |
| Ortalama inceleme süresi | < 60 sn |
| PR başına maliyet | Raporlanır |

## 9. Güvenlik

- Her webhook isteği `X-Hub-Signature-256` HMAC imzası ile doğrulanır; imzasız veya hatalı imzalı istekler `401` alır.
- GitHub App özel anahtarı (`keys/*.pem`) ve `.env` git'e eklenmez (`.gitignore`).
- Installation token'lar 1 saat geçerlidir ve diske yazılmaz.
- Ücretsiz Gemini katmanında gönderilen içerik Google tarafından ürün geliştirmede kullanılabilir. Bu nedenle yalnızca açık kaynak depolar incelenir.

## 10. İP1 gözlemleri ve bilinen kısıtlar

- **Bilinen hatalı örnek** (`samples/user_service.py`, 8 hata): 7 doğru bulgu, 0 yanlış alarm, satır numaralarının tamamı doğru, ~10 sn.
- **Temiz kod** (bu projenin kendi PR'ı): iki ayrı incelemede toplam 5 bulgu; yalnızca 1'i geçerliydi (her çağrıda yeni HTTP istemcisi açılması), diğerleri yanlış alarmdı. Model, sorun az olduğunda bulgu "uydurmaya" meyilli. Bu, 5. aşamadaki doğrulama katmanının gerekliliğini gösteriyor.
- **Tutarlılık:** Aynı koda yapılan iki incelemede farklı bulgular çıktı. Deneylerde her yapılandırma birden fazla kez çalıştırılıp ortalama alınmalı.
- **Ücretsiz katman:** Yoğun saatlerde `503` alınabiliyor; canlı demo için yedek kayıt hazırlanmalı.
- Yorumlar şimdilik PR'a tek bir genel yorum olarak yazılıyor; satıra bağlı yorumlar İP2'de "pull request review" API'si ile yazılacak.

## 11. İlgili çalışmalar (başlangıç listesi)

- Tufano vd., *Towards Automating Code Review Activities*, ICSE 2021.
- Li vd., *Automating Code Review Activities by Large-Scale Pre-training* (CodeReviewer), ESEC/FSE 2022.
- Frömmgen vd., *Resolving Code Review Comments with Machine Learning*, ICSE-SEIP 2024.
- Endüstriyel araçlar: GitHub Copilot code review, CodeRabbit, PR-Agent (Qodo, açık kaynak).

Bu projenin farkı: yorum doğruluğunun etiketli bir test setiyle ölçülmesi ve RAG'ın etkisinin API ve yerel model üzerinde ayrı ayrı karşılaştırılması.
