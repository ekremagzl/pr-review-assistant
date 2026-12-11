"""Doğrulayıcı ajan (app/agents.py) testleri. Model taklit edilir; gerçek istek gönderilmez."""

import asyncio

from app import config, main
from app.agents import (
    REASON_VERIFIER, VERIFIER_SYSTEM_PROMPT, VerifyResult, apply_verdicts, build_verify_prompt, verify_findings,
)
from app.review import ReviewResult
from tests.test_inline import EVENT, patch_github, result
from tests.test_validate import DIFF, finding


def verdicts(*items):
    return VerifyResult.model_validate({"verdicts": [{"index": i, "reason": f"neden {i}", "keep": k} for i, k in items]})


class TwoAgentLLM:
    """İnceleyiciye `review`, doğrulayıcıya `verify` döndürür; doğrulayıcıya giden istemi kaydeder."""
    name = "fake/model"

    def __init__(self, review: ReviewResult, verify: VerifyResult | Exception):
        self.review, self.verify, self.calls = review, verify, []

    async def generate_json(self, system, prompt, schema):
        self.calls.append((system, prompt, schema))
        if schema is ReviewResult:
            return self.review
        if isinstance(self.verify, Exception):
            raise self.verify
        return self.verify


# --------------------------------------------------------------------------- istem
def test_verify_prompt_numbers_findings_after_the_diff():
    p = build_verify_prompt(DIFF, result(finding(line=11), finding(line=42, category="bug_risk", title="Bildirim")).findings)
    assert p.index("## Diff") < p.index("   11 +    log(order.card_number)") < p.index("## İnceleyicinin bulguları")
    assert "1. `app/payments/refunds.py:11` [security, high] Kart numarası loglanıyor" in p
    assert "2. `app/payments/refunds.py:42` [bug_risk, high] Bildirim" in p
    assert "İlgili depo kodu" not in p


def test_verify_prompt_puts_context_first():
    p = build_verify_prompt(DIFF, result(finding()).findings, "### b.py:1-2 · f\n```python\ndef f(): ...\n```")
    assert p.index("İlgili depo kodu") < p.index("### b.py:1-2") < p.index("## Diff")


# --------------------------------------------------------------------------- kararlar
def test_apply_verdicts_drops_only_keep_false():
    r = result(finding(line=11), finding(line=12), finding(line=42))
    kept, rejected = apply_verdicts(r, verdicts((1, True), (2, False), (3, True)))
    assert [f.line for f in kept.findings] == [11, 42]
    assert kept.summary == r.summary
    assert [(x.finding.line, x.reason) for x in rejected] == [(12, f"{REASON_VERIFIER}: neden 2")]


def test_apply_verdicts_keeps_findings_without_a_verdict_and_ignores_bad_indexes():
    r = result(finding(line=11), finding(line=12))
    # 2. bulguya karar yok, 0 ve 9 geçersiz, 1'e iki karar: ilki geçerli
    kept, rejected = apply_verdicts(r, verdicts((0, False), (9, False), (1, True), (1, False)))
    assert [f.line for f in kept.findings] == [11, 12]
    assert rejected == []


def test_verify_does_not_call_model_without_findings():
    llm = TwoAgentLLM(result(), verdicts())
    kept, rejected = asyncio.run(verify_findings(DIFF, result(), llm))
    assert kept.findings == [] and rejected == [] and llm.calls == []


def test_verify_keeps_everything_when_model_fails():
    r = result(finding(line=11))
    llm = TwoAgentLLM(r, TimeoutError("zaman aşımı"))
    kept, rejected = asyncio.run(verify_findings(DIFF, r, llm, "bağlam"))
    assert kept == r and rejected == []
    ((system, prompt, schema),) = llm.calls
    assert system == VERIFIER_SYSTEM_PROMPT and schema is VerifyResult and "bağlam" in prompt


# --------------------------------------------------------------------------- bot akışı
def test_bot_runs_verifier_after_validation_when_enabled(monkeypatch):
    # 10. satır doğrulama katmanında elenir; doğrulayıcıya yalnızca 11 ve 42 gider, 42'yi o eler
    review = result(finding(line=11), finding(line=10), finding(line=42, category="bug_risk"))
    llm = TwoAgentLLM(review, verdicts((1, True), (2, False)))
    calls = patch_github(monkeypatch, review)
    monkeypatch.setattr(main, "get_llm_client", lambda: llm)
    monkeypatch.setattr(config, "VERIFIER_ENABLED", True)
    monkeypatch.setattr(config, "RAG_ENABLED", False)
    asyncio.run(main.run_review(EVENT))
    (body,) = [r["body"] for r in calls["review"]]
    assert [c["line"] for c in calls["review"][0]["comments"]] == [11]
    assert "Doğrulama: 2 bulgu elendi" in body and "fake/model + doğrulayıcı ajan" in body
    verifier_prompt = llm.calls[1][1]
    assert "1. `app/payments/refunds.py:11`" in verifier_prompt and ":10`" not in verifier_prompt


def test_bot_skips_verifier_when_disabled(monkeypatch):
    review = result(finding(line=11))
    llm = TwoAgentLLM(review, verdicts((1, False)))
    calls = patch_github(monkeypatch, review)
    monkeypatch.setattr(main, "get_llm_client", lambda: llm)
    monkeypatch.setattr(config, "VERIFIER_ENABLED", False)
    monkeypatch.setattr(config, "RAG_ENABLED", False)
    asyncio.run(main.run_review(EVENT))
    assert len(llm.calls) == 1
    assert [c["line"] for c in calls["review"][0]["comments"]] == [11]
