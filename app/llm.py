"""LLM sağlayıcıları için ortak arayüz.

İnceleme motoru sadece `generate_json` fonksiyonunu bilir; arkada Gemini mi, Claude mu,
Ollama mı olduğunu bilmez. Böylece İP3'teki "API modeli vs yerel model" karşılaştırması
.env dosyasındaki LLM_PROVIDER / LLM_MODEL ayarını değiştirerek yapılabilir.
"""

import logging
from typing import Protocol, TypeVar

from pydantic import BaseModel

from app import config

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger("pr-review")


class LLMClient(Protocol):
    name: str  # Rapor ve yorumlarda hangi modelin kullanıldığını göstermek için

    async def generate_json(self, system: str, prompt: str, schema: type[T]) -> T:
        """Modele soruyu sorar, cevabı verilen Pydantic şemasına uygun JSON olarak döndürür."""
        ...


class GeminiClient:
    """Gemini istemcisi, yedek model zinciriyle.

    Ücretsiz katmanda modeller yoğunken 503 / 504 verebiliyor ya da cevap vermeden
    bekletebiliyor. Bu yüzden modeller sırayla denenir: biri hata verirse veya
    `timeout_s` içinde cevap vermezse sıradakine geçilir.
    """

    def __init__(self, api_key: str, models: list[str], thinking_level: str = "", timeout_s: float = 45):
        from google import genai
        from google.genai import types

        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=int(timeout_s * 1000),  # milisaniye
                # SDK'nın kendi tekrar denemelerini kapatıyoruz; aynı yoğun modeli
                # tekrar tekrar beklemek yerine yedek modele geçmek daha hızlı.
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        self.models = models
        # Modelin cevap vermeden önce ne kadar "düşüneceği": minimal / low / medium / high.
        # Boş bırakılırsa modelin varsayılanı kullanılır. Düşük seviye = daha hızlı cevap.
        self.thinking_level = thinking_level
        self.last_model = models[0]  # En son başarılı cevap veren model

    @property
    def name(self) -> str:
        return f"{self.last_model} (thinking={self.thinking_level})" if self.thinking_level else self.last_model

    async def generate_json(self, system: str, prompt: str, schema: type[T]) -> T:
        from google.genai import types

        last_error: Exception | None = None
        for model in self.models:
            try:
                response = await self._client.aio.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        # Structured output: model cevabı bu şemaya uygun JSON olarak vermek zorunda
                        response_mime_type="application/json",
                        response_schema=schema,
                        thinking_config=(
                            types.ThinkingConfig(thinking_level=self.thinking_level) if self.thinking_level else None
                        ),
                    ),
                )
                result = schema.model_validate_json(response.text)
                self.last_model = model
                return result
            except Exception as e:  # 503 yoğunluk, 504/zaman aşımı, bozuk JSON...
                logger.warning("%s cevap vermedi (%s); sıradaki model deneniyor", model, str(e)[:120])
                last_error = e
        raise RuntimeError(f"Hiçbir model cevap vermedi: {', '.join(self.models)}") from last_error


def response_format(model: str, schema: type[BaseModel], mode: str) -> dict | str:
    """Ollama'nın `format` alanı.

    JSON şeması verilince Ollama (0.40) alanları alfabetik sırada yazdırıyor: önce category ve explanation,
    sonra file ve line. İnce ayarlı modeller ise eğitimde file, line, category, ... sırasını öğrendi; v4'ün
    3 doğrulama örneğinde bu sıra açıklamaları bozdu ve bir hatayı kaçırttı. İP2 test setinde etki küçük
    (F1: v4 0,444 → 0,490, v2 0,596 → 0,542; 2026-12-03, tek çalıştırma). Eğitimdeki biçimi korumak için
    ince ayarlı modellerde sadece geçerli JSON isteniyor. Ham modeller alan adlarını bilmediği için şemaya ihtiyaç duyuyor.
    Cevap her durumda Pydantic ile doğrulanır.
    """
    if mode == "auto":
        mode = "json" if model.rsplit("/", 1)[-1].startswith("pr-reviewer") else "schema"
    return "json" if mode == "json" else schema.model_json_schema()


def ollama_settings(model: str, think: str = "", num_predict: int = 0) -> tuple[str | None, int]:
    """(düşünme seviyesi, cevap sınırı) — model seçimi ölçümündeki ayarlar (docs/model-secimi.md, eval/kaggle_bench.py).

    gpt-oss cevaptan önce düşünür ve düşündüğü metin de cevap sınırından yer. Ölçümde "low" seviye ve 4096 token
    kullanıldı; botun eski sınırı 2048 olsaydı uzun düşünen istemlerde JSON yarıda kesilebilirdi. Diğer modeller
    (7B, ince ayarlı sürümler) İP2'deki gibi düşünmeden ve 2048 token sınırıyla çalışır.
    think: "" otomatik, "off" kapalı ya da seviye. num_predict: 0 otomatik.
    """
    if think == "off":
        level = None
    elif think:
        level = think
    else:
        level = "low" if model.rsplit("/", 1)[-1].startswith("gpt-oss") else None
    return level, num_predict or (4096 if level else 2048)


class OllamaClient:
    """Bilgisayarda çalışan yerel model (Ollama). Kod hiçbir dış servise gönderilmez.

    Ollama'nın /api/chat endpoint'i `format` alanıyla cevabı JSON'a zorlar; Gemini'deki
    structured output'un yerel karşılığı (hangi modelde ne gönderildiği: response_format).
    """

    def __init__(self, base_url: str, model: str, timeout_s: float = 600, num_ctx: int = 8192):
        self.base_url = base_url
        self.model = model
        self.timeout_s = timeout_s
        self.num_ctx = num_ctx
        self.think, self.num_predict = ollama_settings(model, config.OLLAMA_THINK, config.OLLAMA_NUM_PREDICT)
        self.name = f"ollama/{model}" + (f" (think={self.think})" if self.think else "")
        self.last_stats: dict = {}  # son çağrının süre ve token bilgileri (değerlendirme için)

    async def generate_json(self, system: str, prompt: str, schema: type[T]) -> T:
        import httpx

        body = {
            "model": self.model,
            "stream": False,
            "format": response_format(self.model, schema, config.OLLAMA_FORMAT),
            # temperature 0: aynı girdiye her seferinde aynı cevap (deneylerin tekrarlanabilmesi için)
            # num_predict: cevap uzunluğu sınırı. 10 bulgu ~1500 token tutar; model aynı bulguyu tekrar edip
            # döngüye girerse 10 dk beklemek yerine burada kesilir (bozuk JSON hatası olarak kaydedilir).
            # Düşünen modelde sınır daha geniş (ollama_settings).
            "options": {"temperature": 0, "seed": 42, "num_ctx": self.num_ctx, "num_predict": self.num_predict},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        if self.think:
            body["think"] = self.think  # düşünce ayrı alanda (message.thinking) gelir, content yalnızca JSON
        async with httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout_s) as http:
            response = await http.post("/api/chat", json=body)
            response.raise_for_status()
            data = response.json()

        ns = 1e9
        self.last_stats = {
            "input_tokens": data.get("prompt_eval_count", 0),
            "output_tokens": data.get("eval_count", 0),
            "total_s": data.get("total_duration", 0) / ns,
        }
        return schema.model_validate_json(data["message"]["content"])


def get_llm_client() -> LLMClient:
    """.env ayarlarına göre doğru LLM istemcisini oluşturur."""
    if config.LLM_PROVIDER == "ollama":
        return OllamaClient(config.OLLAMA_BASE_URL, config.LLM_MODEL, config.OLLAMA_TIMEOUT_SECONDS, config.OLLAMA_NUM_CTX)
    if config.LLM_PROVIDER == "gemini":
        if not config.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY .env dosyasında tanımlı değil")
        models = [config.LLM_MODEL] + [m for m in config.LLM_FALLBACK_MODELS if m != config.LLM_MODEL]
        return GeminiClient(config.GEMINI_API_KEY, models, config.LLM_THINKING_LEVEL, config.LLM_TIMEOUT_SECONDS)
    raise RuntimeError(f"Desteklenmeyen LLM_PROVIDER: {config.LLM_PROVIDER}")
