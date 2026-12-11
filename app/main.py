import hashlib
import hmac
import logging
import time

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles

from app import config
from app.agents import verify_findings
from app.github_client import get_installation_token, get_pr_diff, new_http_client, post_pr_comment, post_pr_review
from app.github_events import REVIEW_ACTIONS, PullRequestEvent, parse_pull_request_event
from app.history import ReviewRecord, save_review
from app.llm import get_llm_client
from app.panel import router as panel_router
from app.rag.service import build_pr_context
from app.review import format_review_comment, format_review_summary, inline_comments, review_diff
from app.validate import validate_result

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(message)s")
logger = logging.getLogger("pr-review")

# Proje kapsamı: en fazla 500 satır değişiklik içeren PR'lar incelenir.
MAX_CHANGED_LINES = 500

app = FastAPI()

# Web paneli: API her zaman kayıtlı (PANEL_TOKEN yoksa 503 döner), arayüz ancak derlendiyse sunulur (panel/dist)
app.include_router(panel_router)
PANEL_DIST = config.PROJECT_ROOT / "panel" / "dist"
if PANEL_DIST.is_dir():
    app.mount("/panel", StaticFiles(directory=PANEL_DIST, html=True), name="panel")


@app.get("/health")
async def health():
    """Docker ve sunucu kontrolü için: uygulama ayakta mı. Gizli bilgi döndürmez."""
    return {"ok": True}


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
    """PR'ı uçtan uca inceler: token → kapsam kontrolü → diff → LLM → yorum. Nasıl biterse bitsin geçmişe yazar."""
    started = time.perf_counter()
    repo, number = pr_event.repo_full_name, pr_event.pr_number
    record = ReviewRecord(repo=repo, pr_number=number, title=pr_event.title, head_sha=pr_event.head_sha)
    try:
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
                record.status, record.comment_url = "too_large", url
                logger.info("PR çok büyük, inceleme atlandı: %s", url)
                return

            # 7. PR'ın diff'ini çek. Dosya sayısı sadece satır başındaki başlıklardan sayılır;
            # "diff --git" metni kodun içinde de geçebilir (örn. bu projenin kendi kodu).
            diff = await get_pr_diff(http, token, repo, number)
            file_count = sum(1 for line in diff.splitlines() if line.startswith("diff --git "))
            logger.info("Diff alındı: %d dosya, %d karakter", file_count, len(diff))

            # 7b. RAG (açıksa): repodaki ilgili kodu getir. Başarısız olursa inceleme bağlamsız sürer;
            # bağlam bir iyileştirmedir, incelemeyi engellememeli.
            context, rag_parts = None, None
            if config.RAG_ENABLED:
                try:
                    ctx = await build_pr_context(http, token, repo, pr_event.base_sha, pr_event.head_sha, diff)
                    context = ctx.render() or None
                    logger.info(
                        "RAG bağlamı: %d parça, ~%d token: %s", len(ctx.items), ctx.tokens,
                        "; ".join(f"{it.chunk.file}:{it.chunk.name} ({it.reason})" for it in ctx.items) or "-",
                    )
                    record.rag_parts = rag_parts = len(ctx.items)
                except Exception:
                    logger.exception("RAG bağlamı alınamadı, inceleme bağlamsız yapılacak")

            # 8. LLM ile incele. Hiçbir model cevap vermezse (ücretsiz katmanda yoğunluk)
            # PR sahibi sessizce beklemesin diye PR'a kısa bir bilgi notu yazılır.
            llm = get_llm_client()
            record.model = llm.name
            try:
                result = await review_diff(diff, llm, context)
            except Exception:
                logger.exception("PR #%s: LLM incelemesi yapılamadı", number)
                record.status = "llm_error"
                await post_pr_comment(
                    http,
                    token,
                    repo,
                    number,
                    "⚠️ **PR İnceleme Asistanı:** Yapay zeka servisi şu an yoğun olduğu için inceleme yapılamadı. "
                    "Birkaç dakika sonra PR'ı kapatıp yeniden açarak tekrar deneyebilirsiniz.",
                )
                return
            # Ad incelemeden SONRA okunur: ana model yoğunsa cevabı yedek model vermiş olabilir
            record.model = llm.name
            model_name = f"{llm.name} + RAG ({rag_parts} bağlam parçası)" if rag_parts is not None else llm.name
            logger.info("İnceleme bitti: %d bulgu, %.1f sn (%s)", len(result.findings),
                        time.perf_counter() - started, model_name)

            # 9. Doğrulama katmanı: diff'te olmayan dosya/satıra yazılan ve tekrar eden bulguları ele
            result, rejected = validate_result(result, diff)

            # 9b. Doğrulayıcı ajan (açıksa): kalan bulguları koda karşı kontrol eder, kanıtı olmayanları eler
            if config.VERIFIER_ENABLED and result.findings:
                result, dropped = await verify_findings(diff, result, llm, context)
                rejected += dropped
                model_name += " + doğrulayıcı ajan"
                logger.info("Doğrulayıcı ajan: %d bulgu elendi, %d kaldı", len(dropped), len(result.findings))
            duration = time.perf_counter() - started
            for r in rejected:
                logger.info("Elendi (%s): %s:%s %s", r.reason, r.finding.file, r.finding.line, r.finding.title)
            record.summary, record.rejected_count = result.summary, len(rejected)
            record.findings = [f.model_dump(mode="json") for f in result.findings]

            # 10. Sonucu PR'a yaz. Bulgu varsa satır içi inceleme: her bulgu ilgili satırın yanına düşer.
            # GitHub incelemeyi reddederse (örn. 422: satır diff'te görünmüyor) bulgular kaybolmasın diye
            # eski yönteme, tek parça genel yoruma dönülür.
            if result.findings:
                try:
                    summary = format_review_summary(result, model_name, pr_event.head_sha, duration, len(rejected))
                    url = await post_pr_review(
                        http, token, repo, number, pr_event.head_sha, summary, inline_comments(result)
                    )
                    record.status, record.comment_url = "done", url
                    logger.info("Satır içi inceleme yazıldı (%d yorum): %s", len(result.findings), url)
                    return
                except httpx.HTTPStatusError as e:
                    logger.warning(
                        "Satır içi inceleme reddedildi (%s): %s — genel yoruma dönülüyor",
                        e.response.status_code, e.response.text[:300],
                    )
            comment = format_review_comment(result, repo, pr_event.head_sha, model_name, duration, len(rejected))
            url = await post_pr_comment(http, token, repo, number, comment)
            record.status, record.comment_url = "done", url
            logger.info("Yorum yazıldı: %s", url)

    except Exception:
        # Arka plan görevindeki hatalar GitHub'a dönmez; en azından terminalde görelim
        logger.exception("PR #%s incelenirken hata oluştu", pr_event.pr_number)
    finally:
        record.duration_s = time.perf_counter() - started
        await save_review(record)
