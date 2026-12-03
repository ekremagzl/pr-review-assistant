"""İnceleme geçmişi ve panel API'si. GitHub, model ve veritabanı taklit edilir."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from app import config, history, main, panel
from app.history import MemoryHistory, ReviewRecord
from tests.test_inline import EVENT, result
from tests.test_validate import DIFF, finding

AUTH = {"Authorization": "Bearer gizli-anahtar"}


def record(repo="o/r", n=1, **kw):
    return ReviewRecord(repo=repo, pr_number=n, title=f"PR {n}", head_sha="abc", status="done", **kw)


@pytest.fixture
def store(monkeypatch):
    s = MemoryHistory()
    monkeypatch.setattr(config, "PANEL_TOKEN", "gizli-anahtar")
    main.app.dependency_overrides[panel.get_history] = lambda: s
    yield s
    main.app.dependency_overrides.clear()


# ---------------------------------------------------------------------------------- panel API
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer yanlis"}, {"Authorization": "Basic gizli-anahtar"}])
@pytest.mark.parametrize("path", ["/api/reviews", "/api/reviews/1"])
def test_api_requires_token(store, headers, path):
    store.save(record())
    assert TestClient(main.app).get(path, headers=headers).status_code == 401


def test_api_closed_when_token_is_not_configured(store, monkeypatch):
    monkeypatch.setattr(config, "PANEL_TOKEN", "")
    assert TestClient(main.app).get("/api/reviews", headers={"Authorization": "Bearer "}).status_code == 503


def test_list_is_newest_first_filtered_and_paged(store):
    for n in (1, 2, 3):
        store.save(record(n=n, findings=[{"severity": "high"}, {"severity": "low"}]))
    store.save(record(repo="o/diger", n=9))
    client = TestClient(main.app)
    body = client.get("/api/reviews", params={"repo": "o/r", "limit": 2, "offset": 1}, headers=AUTH).json()
    assert [x["pr_number"] for x in body["items"]] == [2, 1]
    assert (body["total"], body["repos"]) == (3, ["o/diger", "o/r"])
    assert body["items"][0]["severity_counts"] == {"high": 1, "medium": 0, "low": 1}
    assert "findings" not in body["items"][0]
    assert client.get("/api/reviews", params={"limit": 1000}, headers=AUTH).status_code == 422


def test_tabs_filter_and_count(store):
    store.save(record(n=1, findings=[{"severity": "high"}, {"severity": "low"}]))
    store.save(record(n=2, findings=[{"severity": "medium"}]))
    store.save(record(n=3))
    store.save(ReviewRecord(repo="o/r", pr_number=4, title="PR 4", head_sha="abc", status="llm_error"))
    store.save(record(repo="o/diger", n=5, findings=[{"severity": "high"}]))
    client = TestClient(main.app)

    def numbers(**params):
        body = client.get("/api/reviews", params=params, headers=AUTH).json()
        return [x["pr_number"] for x in body["items"]], body["total"]

    assert numbers(view="high") == ([5, 1], 2)
    assert numbers(view="high", repo="o/r") == ([1], 1)
    assert numbers(view="clean") == ([3], 1)
    assert numbers(view="failed") == ([4], 1)
    body = client.get("/api/reviews", params={"repo": "o/r"}, headers=AUTH).json()
    assert body["counts"] == {"all": 4, "high": 1, "clean": 1, "failed": 1}
    assert client.get("/api/reviews", params={"view": "yanlis"}, headers=AUTH).status_code == 422


def test_detail_and_missing(store):
    store.save(record(summary="Özet", findings=[{"severity": "high", "title": "Hata"}]))
    client = TestClient(main.app)
    body = client.get("/api/reviews/1", headers=AUTH).json()
    assert (body["summary"], body["findings"][0]["title"]) == ("Özet", "Hata")
    assert client.get("/api/reviews/99", headers=AUTH).status_code == 404


# ---------------------------------------------------------------------------------- botun kaydı
def run_bot(monkeypatch, review, event=EVENT):
    """run_review'i sahte GitHub ile çalıştırır, geçmişe yazılan kaydı döndürür."""
    saved = []

    class LLM:
        name = "ana-model"

    async def fake_review(diff, llm, context=None):
        return review(llm)

    async def value(x):
        return x

    async def save(r):
        saved.append(r)

    monkeypatch.setattr(config, "RAG_ENABLED", False)
    monkeypatch.setattr(main, "get_installation_token", lambda *a: value("t"))
    monkeypatch.setattr(main, "get_pr_diff", lambda *a: value(DIFF))
    monkeypatch.setattr(main, "post_pr_review", lambda *a: value("https://github.com/o/r/pull/7#review"))
    monkeypatch.setattr(main, "post_pr_comment", lambda *a: value("https://github.com/o/r/pull/7#yorum"))
    monkeypatch.setattr(main, "get_llm_client", LLM)
    monkeypatch.setattr(main, "review_diff", fake_review)
    monkeypatch.setattr(main, "save_review", save)
    asyncio.run(main.run_review(event))
    (r,) = saved
    return r


def test_bot_saves_review_with_the_model_that_answered(monkeypatch):
    def review(llm):
        llm.name = "yedek-model"  # ana model yoğundu
        return result(finding(line=11), finding(line=9999))

    r = run_bot(monkeypatch, review)
    assert (r.status, r.model, r.rag_parts, r.rejected_count) == ("done", "yedek-model", None, 1)
    assert [f["line"] for f in r.findings] == [11]
    assert r.comment_url.endswith("#review") and r.duration_s > 0


def test_bot_saves_failures_too(monkeypatch):
    def broken(llm):
        raise RuntimeError("503")

    assert run_bot(monkeypatch, broken).status == "llm_error"


def test_bot_saves_too_large_pr(monkeypatch):
    from dataclasses import replace

    r = run_bot(monkeypatch, None, replace(EVENT, changed_lines=501))
    assert (r.status, r.findings) == ("too_large", [])


def test_save_review_never_raises(monkeypatch):
    def down():
        raise OSError("veritabanı kapalı")

    monkeypatch.setattr(config, "POSTGRES_USER", "u")
    monkeypatch.setattr(history, "new_history", down)
    asyncio.run(history.save_review(record()))
