import hashlib
import hmac
import logging
import time

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request

from app import config
from app.github_client import get_installation_token, get_pr_diff, post_pr_comment
from app.github_events import REVIEW_ACTIONS, PullRequestEvent, parse_pull_request_event
from app.llm import get_llm_client
from app.review import format_review_comment, review_diff

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(message)s")
logger = logging.getLogger("pr-review")

# Proje kapsamı: en fazla 500 satır değişiklik içeren PR'lar incelenir.
MAX_CHANGED_LINES = 500

app = FastAPI()


def verify_signature(body: bytes, signature: str) -> bool:
    expected = "sha256=" + hmac.new(config.GITHUB_WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@app.post("/webhook")
async def webhook(request: Request, background_tasks: BackgroundTasks):
    body = await request.body()

    # 1. İmza kontrolü: istek gerçekten GitHub'dan mı geliyor?
    if not verify_signature(body, request.headers.get("X-Hub-Signature-256", "")):
        raise HTTPException(status_code=401, detail="Invalid signature")

    # 2. Olay türü: sadece pull_request olaylarıyla ilgileniyoruz
    event = request.headers.get("X-GitHub-Event")
    if event != "pull_request":
        logger.info("Atlandı: event=%s", event)
        return {"ok": True, "skipped": f"event={event}"}

    # 3. Aksiyon: PR kapandı, etiketlendi vb. durumlarda inceleme yapmıyoruz
    payload = await request.json()
    action = payload.get("action")
    if action not in REVIEW_ACTIONS:
        logger.info("Atlandı: pull_request action=%s", action)
        return {"ok": True, "skipped": f"action={action}"}

    # 4. İnceleme için gereken bilgileri çıkar ve incelemeyi arka plana at.
    # GitHub webhook'a 10 sn içinde cevap bekler; LLM daha uzun sürebileceği için
    # önce 200 dönüyoruz, inceleme cevap gönderildikten sonra çalışıyor.
    pr_event = parse_pull_request_event(payload)
    logger.info("İncelenecek PR: %s", pr_event)
    background_tasks.add_task(run_review, pr_event)

    return {"ok": True, "queued": True}


async def run_review(pr_event: PullRequestEvent) -> None:
    """PR'ı uçtan uca inceler: token → kapsam kontrolü → diff → LLM → yorum."""
    try:
        started = time.perf_counter()

        # 5. App olarak token al
        token = await get_installation_token(pr_event.installation_id)

        # 6. Kapsam kontrolü: çok büyük PR'ları incelemeden geç, nedenini PR'a yaz
        if pr_event.changed_lines > MAX_CHANGED_LINES:
            url = await post_pr_comment(
                token,
                pr_event.repo_full_name,
                pr_event.pr_number,
                f"⚠️ Bu PR {pr_event.changed_lines} satır değişiklik içeriyor. "
                f"Asistan en fazla {MAX_CHANGED_LINES} satırlık PR'ları inceler; inceleme atlandı.",
            )
            logger.info("PR çok büyük, inceleme atlandı: %s", url)
            return

        # 7. PR'ın diff'ini çek
        diff = await get_pr_diff(token, pr_event.repo_full_name, pr_event.pr_number)
        logger.info("Diff alındı: %d dosya, %d karakter", diff.count("diff --git "), len(diff))

        # 8. LLM ile incele
        llm = get_llm_client()
        result = await review_diff(diff, llm)
        duration = time.perf_counter() - started
        logger.info("İnceleme bitti: %d bulgu, %.1f sn (%s)", len(result.findings), duration, llm.name)

        # 9. Sonucu PR'a yorum olarak yaz
        comment = format_review_comment(result, pr_event.repo_full_name, pr_event.head_sha, llm.name, duration)
        url = await post_pr_comment(token, pr_event.repo_full_name, pr_event.pr_number, comment)
        logger.info("Yorum yazıldı: %s", url)

    except Exception:
        # Arka plan görevindeki hatalar GitHub'a dönmez; en azından terminalde görelim
        logger.exception("PR #%s incelenirken hata oluştu", pr_event.pr_number)
