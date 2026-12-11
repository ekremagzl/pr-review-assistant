"""Ollama'ya gönderilen cevap biçimi: ince ayarlı modele şema dayatılmaz, ham modele dayatılır."""
import json

from app.llm import response_format
from app.review import ReviewResult

SCHEMA = ReviewResult.model_json_schema()


def test_auto_uses_json_for_finetuned_models():
    for model in ("pr-reviewer-7b-v4", "pr-reviewer-7b-v2:latest", "ekrem/pr-reviewer-7b"):
        assert response_format(model, ReviewResult, "auto") == "json"


def test_auto_uses_schema_for_base_models():
    assert response_format("qwen2.5-coder:7b", ReviewResult, "auto") == SCHEMA


def test_explicit_mode_overrides_model_name():
    assert response_format("pr-reviewer-7b-v4", ReviewResult, "schema") == SCHEMA
    assert response_format("qwen2.5-coder:7b", ReviewResult, "json") == "json"


# ---------------------------------------------------------------- düşünme seviyesi ve cevap sınırı (ollama_settings)
import asyncio  # noqa: E402

import httpx  # noqa: E402

from app import config  # noqa: E402
from app.llm import OllamaClient, ollama_settings  # noqa: E402


def test_gpt_oss_thinks_low_with_wider_limit():
    """Model seçimi ölçümündeki ayar: düşünme low, 4096 token (docs/model-secimi.md)."""
    assert ollama_settings("gpt-oss:20b") == ("low", 4096)
    assert ollama_settings("library/gpt-oss:20b") == ("low", 4096)


def test_other_models_keep_ip2_settings():
    for model in ("qwen2.5-coder:7b", "pr-reviewer-7b-v2", "qwen3-coder:30b"):
        assert ollama_settings(model) == (None, 2048)


def test_env_overrides():
    assert ollama_settings("gpt-oss:20b", think="off") == (None, 2048)
    assert ollama_settings("gpt-oss:20b", think="high") == ("high", 4096)
    assert ollama_settings("gpt-oss:20b", num_predict=8000) == ("low", 8000)
    assert ollama_settings("qwen2.5-coder:7b", think="low") == ("low", 4096)


def _sent_body(monkeypatch, model: str) -> dict:
    """OllamaClient'ın /api/chat'e gönderdiği gövde (ağa çıkmadan)."""
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": '{"summary": "", "findings": []}'}})

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(config, "OLLAMA_THINK", "")
    monkeypatch.setattr(config, "OLLAMA_NUM_PREDICT", 0)
    asyncio.run(OllamaClient("http://ollama", model).generate_json("sistem", "istem", ReviewResult))
    return sent


def test_request_body_for_gpt_oss(monkeypatch):
    body = _sent_body(monkeypatch, "gpt-oss:20b")
    assert body["think"] == "low"
    assert body["options"]["num_predict"] == 4096
    assert body["format"] == SCHEMA


def test_request_body_for_7b_has_no_think(monkeypatch):
    body = _sent_body(monkeypatch, "qwen2.5-coder:7b")
    assert "think" not in body
    assert body["options"]["num_predict"] == 2048
