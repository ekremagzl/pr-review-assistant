"""Web panelinin API'si: inceleme listesi ve ayrıntısı.

Kayıtlarda özel repoların kod bulguları olabilir ve bu sunucu webhook için internete açıktır. Bu yüzden
her istek PANEL_TOKEN ister (Authorization: Bearer ...). PANEL_TOKEN tanımlı değilse panel kapalıdır.
"""

import hmac
from collections.abc import Iterator
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from app import config
from app.history import History, ReviewRecord, new_history


def require_token(request: Request) -> None:
    if not config.PANEL_TOKEN:
        raise HTTPException(status_code=503, detail="Panel kapalı: PANEL_TOKEN tanımlı değil")
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    # bytes: compare_digest, ASCII olmayan metinde hata verir
    if scheme.lower() != "bearer" or not hmac.compare_digest(token.encode(), config.PANEL_TOKEN.encode()):
        raise HTTPException(status_code=401, detail="Geçersiz panel anahtarı")


def get_history() -> Iterator[History]:
    try:
        history = new_history()
    except Exception:
        raise HTTPException(status_code=503, detail="Veritabanına bağlanılamadı") from None
    try:
        yield history
    finally:
        history.close()


# Anahtar kontrolü router'da: veritabanı bağlantısı ancak geçerli anahtardan sonra açılır
router = APIRouter(prefix="/api", dependencies=[Depends(require_token)])


def _base(r: ReviewRecord) -> dict:
    return {
        "id": r.id, "created_at": r.created_at, "repo": r.repo, "pr_number": r.pr_number, "title": r.title,
        "head_sha": r.head_sha, "status": r.status, "model": r.model, "rag_parts": r.rag_parts,
        "rejected_count": r.rejected_count, "duration_s": round(r.duration_s, 1), "comment_url": r.comment_url,
    }


@router.get("/reviews")
def list_reviews(
    repo: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    view: Literal["all", "high", "clean", "failed"] = "all",  # paneldeki sekme (history.VIEWS)
    history: History = Depends(get_history),
):
    rows, total = history.recent(repo or None, limit, offset, view)
    items = []
    for r in rows:
        counts = {s: sum(f.get("severity") == s for f in r.findings) for s in ("high", "medium", "low")}
        items.append({**_base(r), "finding_count": len(r.findings), "severity_counts": counts})
    return {"items": items, "total": total, "repos": history.repos(), "counts": history.counts(repo or None)}


@router.get("/reviews/{review_id}")
def get_review(review_id: int, history: History = Depends(get_history)):
    r = history.get(review_id)
    if r is None:
        raise HTTPException(status_code=404, detail="İnceleme bulunamadı")
    findings = [{**f, "index": i} for i, f in enumerate(r.findings)]
    return {**_base(r), "summary": r.summary, "findings": findings}

