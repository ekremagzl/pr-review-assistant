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


def get_llm_client() -> LLMClient:
    """.env ayarlarına göre doğru LLM istemcisini oluşturur."""
    if config.LLM_PROVIDER == "gemini":
        if not config.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY .env dosyasında tanımlı değil")
        models = [config.LLM_MODEL] + [m for m in config.LLM_FALLBACK_MODELS if m != config.LLM_MODEL]
        return GeminiClient(config.GEMINI_API_KEY, models, config.LLM_THINKING_LEVEL, config.LLM_TIMEOUT_SECONDS)
    raise RuntimeError(f"Desteklenmeyen LLM_PROVIDER: {config.LLM_PROVIDER}")
