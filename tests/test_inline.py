"""Satır içi (inline) inceleme testleri: yorum biçimi ve botun akışı.

Akış testlerinde GitHub ve model taklit edilir (monkeypatch); gerçek istek gönderilmez.
"""

import asyncio

import httpx

from app import main
from app.github_events import PullRequestEvent
from app.review import ReviewResult, format_review_summary, inline_comments
from tests.test_validate import DIFF, finding

EVENT = PullRequestEvent("opened", 1, "o/r", 7, "Başlık", "abcdef1234567", 10)


def result(*findings):
    return ReviewResult.model_validate({"summary": "Özet cümlesi.", "findings": list(findings)})


# --------------------------------------------------------------------------- biçim
def test_inline_comments_payload_sorted_by_severity():
    r = result(finding(line=42, category="bug_risk", severity="low", title="Bildirim kontrolsüz"),
               finding(line=11, severity="high"))
    comments = inline_comments(r)
    assert [(c["path"], c["line"], c["side"]) for c in comments] == [
        ("app/payments/refunds.py", 11, "RIGHT"), ("app/payments/refunds.py", 42, "RIGHT")]
    assert comments[0]["body"].startswith("🔴 **Güvenlik** · önem: yüksek")
    assert "**Kart numarası loglanıyor**" in comments[0]["body"] and "**Öneri:**" in comments[0]["body"]


def test_summary_lists_findings_and_footer():
    text = format_review_summary(result(finding()), "ollama/pr-reviewer-7b-v2", "abcdef1234567", 71.2, 2)
    assert "**Özet:** Özet cümlesi." in text
    assert "- 🔴 [Güvenlik] Kart numarası loglanıyor — `app/payments/refunds.py:11`" in text
    assert "Model: `ollama/pr-reviewer-7b-v2` · Commit: `abcdef1` · Süre: 71.2 sn · Doğrulama: 2 bulgu elendi" in text


# --------------------------------------------------------------------------- akış (run_review)
class FakeLLM:
    name = "fake/model"

    def __init__(self, review: ReviewResult):
        self.review = review

    async def generate_json(self, system, prompt, schema):
        return self.review


def patch_github(monkeypatch, review: ReviewResult, review_status: int | None = None):
    """GitHub ve modeli taklit eder; hangi fonksiyonun ne ile çağrıldığını kaydeder."""
    calls = {"review": [], "comment": []}

    async def fake_token(http, installation_id):
        return "token"

    async def fake_diff(http, token, repo, number):
        return DIFF

    async def fake_review(http, token, repo, number, sha, body, comments):
        calls["review"].append({"sha": sha, "body": body, "comments": comments})
        if review_status:
            request = httpx.Request("POST", "https://api.github.com/x")
            raise httpx.HTTPStatusError("reddedildi", request=request,
                                        response=httpx.Response(review_status, request=request, text="Unprocessable"))
        return "https://github.com/o/r/pull/7#pullrequestreview-1"

    async def fake_comment(http, token, repo, number, body):
        calls["comment"].append(body)
        return "https://github.com/o/r/pull/7#issuecomment-1"

    monkeypatch.setattr(main, "get_installation_token", fake_token)
    monkeypatch.setattr(main, "get_pr_diff", fake_diff)
    monkeypatch.setattr(main, "post_pr_review", fake_review)
    monkeypatch.setattr(main, "post_pr_comment", fake_comment)
    monkeypatch.setattr(main, "get_llm_client", lambda: FakeLLM(review))
    return calls


def test_findings_are_posted_as_inline_review(monkeypatch):
    # Biri geçerli, biri bağlam satırına (10) yazılmış: doğrulama ikincisini eler
    calls = patch_github(monkeypatch, result(finding(line=11), finding(line=10)))
    asyncio.run(main.run_review(EVENT))
    assert calls["comment"] == []
    (review,) = calls["review"]
    assert review["sha"] == "abcdef1234567"
    assert [(c["path"], c["line"]) for c in review["comments"]] == [("app/payments/refunds.py", 11)]
    assert "Doğrulama: 1 bulgu elendi" in review["body"]


def test_falls_back_to_single_comment_when_github_rejects_review(monkeypatch):
    calls = patch_github(monkeypatch, result(finding(line=11)), review_status=422)
    asyncio.run(main.run_review(EVENT))
    assert len(calls["review"]) == 1 and len(calls["comment"]) == 1
    assert "Kart numarası loglanıyor" in calls["comment"][0]


def test_no_findings_posts_plain_comment(monkeypatch):
    calls = patch_github(monkeypatch, result(finding(line=10)))  # tek bulgu elenir -> bulgu kalmaz
    asyncio.run(main.run_review(EVENT))
    assert calls["review"] == []
    assert "Bu PR'da bir sorun bulunmadı" in calls["comment"][0]
