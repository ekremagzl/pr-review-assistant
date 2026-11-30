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
    # İnce ayar yapılan temel model; ince ayarlı sürüm Ollama'ya başka bir adla yüklenir
    "ollama": "qwen2.5-coder:7b",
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
