import hashlib
import hmac
import logging
import time

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request

from app import config
from app.github_client import get_installation_token, get_pr_diff, new_http_client, post_pr_comment, post_pr_review
from app.github_events import REVIEW_ACTIONS, PullRequestEvent, parse_pull_request_event
from app.llm import get_llm_client
from app.review import format_review_comment, format_review_summary, inline_comments, review_diff
from app.validate import validate_result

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
        repo, number = pr_event.repo_full_name, pr_event.pr_number

        # Bir inceleme boyunca tek HTTP istemcisi (bağlantı havuzu) kullanılır
        async with new_http_client() as http:
            # 5. App olarak token al
            token = await get_installation_token(http, pr_event.installation_id)

            # 6. Kapsam kontrolü: çok büyük PR'ları incelemeden geç, nedenini PR'a yaz
            if pr_event.changed_lines > MAX_CHANGED_LINES:
                url = await post_pr_comment(
                    http,
                    token,
                    repo,
                    number,
                    f"⚠️ Bu PR {pr_event.changed_lines} satır değişiklik içeriyor. "
                    f"Asistan en fazla {MAX_CHANGED_LINES} satırlık PR'ları inceler; inceleme atlandı.",
                )
                logger.info("PR çok büyük, inceleme atlandı: %s", url)
                return

            # 7. PR'ın diff'ini çek. Dosya sayısı sadece satır başındaki başlıklardan sayılır;
            # "diff --git" metni kodun içinde de geçebilir (örn. bu projenin kendi kodu).
            diff = await get_pr_diff(http, token, repo, number)
            file_count = sum(1 for line in diff.splitlines() if line.startswith("diff --git "))
            logger.info("Diff alındı: %d dosya, %d karakter", file_count, len(diff))

            # 8. LLM ile incele. Hiçbir model cevap vermezse (ücretsiz katmanda yoğunluk)
            # PR sahibi sessizce beklemesin diye PR'a kısa bir bilgi notu yazılır.
            llm = get_llm_client()
            try:
                result = await review_diff(diff, llm)
            except Exception:
                logger.exception("PR #%s: LLM incelemesi yapılamadı", number)
                await post_pr_comment(
                    http,
                    token,
                    repo,
                    number,
                    "⚠️ **PR İnceleme Asistanı:** Yapay zeka servisi şu an yoğun olduğu için inceleme yapılamadı. "
                    "Birkaç dakika sonra PR'ı kapatıp yeniden açarak tekrar deneyebilirsiniz.",
                )
                return
            duration = time.perf_counter() - started
            logger.info("İnceleme bitti: %d bulgu, %.1f sn (%s)", len(result.findings), duration, llm.name)

            # 9. Doğrulama katmanı: diff'te olmayan dosya/satıra yazılan ve tekrar eden bulguları ele
            result, rejected = validate_result(result, diff)
            for r in rejected:
                logger.info("Elendi (%s): %s:%s %s", r.reason, r.finding.file, r.finding.line, r.finding.title)

            # 10. Sonucu PR'a yaz. Bulgu varsa satır içi inceleme: her bulgu ilgili satırın yanına düşer.
            # GitHub incelemeyi reddederse (örn. 422: satır diff'te görünmüyor) bulgular kaybolmasın diye
            # eski yönteme, tek parça genel yoruma dönülür.
            if result.findings:
                try:
                    summary = format_review_summary(result, llm.name, pr_event.head_sha, duration, len(rejected))
                    url = await post_pr_review(
                        http, token, repo, number, pr_event.head_sha, summary, inline_comments(result)
                    )
                    logger.info("Satır içi inceleme yazıldı (%d yorum): %s", len(result.findings), url)
                    return
                except httpx.HTTPStatusError as e:
                    logger.warning(
                        "Satır içi inceleme reddedildi (%s): %s — genel yoruma dönülüyor",
                        e.response.status_code, e.response.text[:300],
                    )
            comment = format_review_comment(result, repo, pr_event.head_sha, llm.name, duration, len(rejected))
            url = await post_pr_comment(http, token, repo, number, comment)
            logger.info("Yorum yazıldı: %s", url)

    except Exception:
        # Arka plan görevindeki hatalar GitHub'a dönmez; en azından terminalde görelim
        logger.exception("PR #%s incelenirken hata oluştu", pr_event.pr_number)
