"""Ollama'ya gönderilen cevap biçimi: ince ayarlı modele şema dayatılmaz, ham modele dayatılır."""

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
