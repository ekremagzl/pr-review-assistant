"""Ortam değişkenlerini tek yerden okur. Eksik ayar varsa uygulama açılırken hata verir."""

import os
from pathlib import Path

import dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
dotenv.load_dotenv(PROJECT_ROOT / ".env")


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} .env dosyasında tanımlı değil")
    return value


GITHUB_WEBHOOK_SECRET = _required("GITHUB_WEBHOOK_SECRET")
GITHUB_APP_ID = _required("GITHUB_APP_ID")

# Yol göreli verilmişse proje klasörüne göre çözülür (uygulama nereden çalıştırılırsa çalıştırılsın).
_key_path = Path(_required("GITHUB_PRIVATE_KEY_PATH"))
if not _key_path.is_absolute():
    _key_path = PROJECT_ROOT / _key_path
if not _key_path.exists():
    raise RuntimeError(f"GitHub App özel anahtarı bulunamadı: {_key_path}")
GITHUB_PRIVATE_KEY = _key_path.read_text()

# LLM ayarları. Anahtar burada zorunlu değil; sağlayıcı seçilince app/llm.py kontrol eder.
# "gemini" = bulut API (karşılaştırma için), "ollama" = bilgisayarda çalışan yerel model
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
_DEFAULT_MODELS = {
    # 3.5-flash + low: test PR'da 3.8-flash ile aynı bulgular, ~7 sn (3.8 ücretsiz katmanda sık 503 veriyor)
    "gemini": "gemini-3.5-flash",
    # Ana model (docs/model-secimi.md, 10 Aralık 2026): 13,4 GB, 16 GB'lık bir ekran kartına sığar.
    # Eski ince ayar deneyleri qwen2.5-coder:7b ve pr-reviewer-7b-* ile LLM_MODEL verilerek tekrarlanabilir.
    "ollama": "gpt-oss:20b",
}
LLM_MODEL = (os.getenv("LLM_MODEL") or _DEFAULT_MODELS.get(LLM_PROVIDER, "")).strip()
LLM_THINKING_LEVEL = os.getenv("LLM_THINKING_LEVEL", "low").strip().lower()
# Ana model yoğunsa (503) veya zamanında cevap vermezse sırayla denenecek yedek modeller
LLM_FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv("LLM_FALLBACK_MODELS", "gemini-3.5-flash-lite,gemini-3.6-flash").split(",")
    if m.strip()
]
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

# Yerel model (Ollama). 7B bu bilgisayarda bir PR'ı ~2-3 dakikada inceliyor, zaman aşımı geniş tutuldu.
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip()
OLLAMA_TIMEOUT_SECONDS = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "600"))
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))  # bağlam penceresi (token)
# Cevap biçimi: "schema" = JSON şeması dayatılır, "json" = sadece geçerli JSON istenir,
# "auto" = ince ayarlı modellerde (pr-reviewer-*) json, diğerlerinde schema. Nedeni: app/llm.py response_format
OLLAMA_FORMAT = os.getenv("OLLAMA_FORMAT", "auto").strip().lower()
if OLLAMA_FORMAT not in {"auto", "schema", "json"}:
    raise RuntimeError(f"OLLAMA_FORMAT geçersiz: {OLLAMA_FORMAT!r} (auto, schema veya json olmalı)")
# Düşünen modellerde (gpt-oss) düşünme seviyesi: boş = otomatik (gpt-oss'ta low), off, low, medium, high
OLLAMA_THINK = os.getenv("OLLAMA_THINK", "").strip().lower()
if OLLAMA_THINK not in {"", "off", "low", "medium", "high"}:
    raise RuntimeError(f"OLLAMA_THINK geçersiz: {OLLAMA_THINK!r} (boş, off, low, medium veya high olmalı)")
# Cevap uzunluğu sınırı (token). 0 = otomatik: düşünen modelde 4096, diğerlerinde 2048. Nedeni: app/llm.py ollama_settings
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "0"))

# RAG: repodaki ilgili kodu bulup prompta ekler. Kapalıyken bot İP2'deki gibi sadece diff'e bakar.
RAG_ENABLED = os.getenv("RAG_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
# Prompta eklenecek bağlamın üst sınırı (yaklaşık token). Diff + cevap ile birlikte 8192'ye sığmalı.
RAG_TOKEN_BUDGET = int(os.getenv("RAG_TOKEN_BUDGET", "2000"))
# Embedding modeli de Ollama'da yerel çalışır; kod bilgisayardan çıkmaz
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text").strip()

# Doğrulayıcı ajan (app/agents.py): inceleyicinin bulgularını ikinci bir model çağrısıyla koda karşı kontrol eder,
# kanıtı olmayanları eler. Deney aşamasında, varsayılan kapalı. Açılınca inceleme süresi yaklaşık iki katına çıkar.
VERIFIER_ENABLED = os.getenv("VERIFIER_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}

# Vektör veritabanı (docker-compose.yml: PostgreSQL + pgvector)
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost").strip()
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_USER = os.getenv("POSTGRES_USER", "").strip()
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "").strip()
POSTGRES_DB = os.getenv("POSTGRES_DB", "").strip()

# Web panelinin giriş anahtarı (uzun, rastgele bir metin). Boşsa panel API'si kapalıdır.
PANEL_TOKEN = os.getenv("PANEL_TOKEN", "").strip()
