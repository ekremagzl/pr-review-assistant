"""LLM sağlayıcıları için ortak arayüz.

İnceleme motoru sadece `generate_json` fonksiyonunu bilir; arkada Gemini mi, Claude mu,
Ollama mı olduğunu bilmez. Böylece İP3'teki "API modeli vs yerel model" karşılaştırması
.env dosyasındaki LLM_PROVIDER / LLM_MODEL ayarını değiştirerek yapılabilir.
"""

from typing import Protocol, TypeVar

from pydantic import BaseModel

from app import config

T = TypeVar("T", bound=BaseModel)


class LLMClient(Protocol):
    name: str  # Rapor ve yorumlarda hangi modelin kullanıldığını göstermek için

    async def generate_json(self, system: str, prompt: str, schema: type[T]) -> T:
        """Modele soruyu sorar, cevabı verilen Pydantic şemasına uygun JSON olarak döndürür."""
        ...


class GeminiClient:
    def __init__(self, api_key: str, model: str, thinking_level: str = ""):
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self.model = model
        # Modelin cevap vermeden önce ne kadar "düşüneceği": minimal / low / medium / high.
        # Boş bırakılırsa modelin varsayılanı kullanılır. Düşük seviye = daha hızlı cevap.
        self.thinking_level = thinking_level
        self.name = f"{model} (thinking={thinking_level})" if thinking_level else model

    async def generate_json(self, system: str, prompt: str, schema: type[T]) -> T:
        from google.genai import types

        response = await self._client.aio.models.generate_content(
            model=self.model,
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
        return schema.model_validate_json(response.text)


def get_llm_client() -> LLMClient:
    """.env ayarlarına göre doğru LLM istemcisini oluşturur."""
    if config.LLM_PROVIDER == "gemini":
        if not config.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY .env dosyasında tanımlı değil")
        return GeminiClient(config.GEMINI_API_KEY, config.LLM_MODEL, config.LLM_THINKING_LEVEL)
    raise RuntimeError(f"Desteklenmeyen LLM_PROVIDER: {config.LLM_PROVIDER}")
