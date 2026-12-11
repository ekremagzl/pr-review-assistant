"""Çok ajanlı inceleme (İP3 deneyi): iki ajan, iki ayrı görev.

    1. İnceleyici ajan  : diff'i (ve RAG açıksa depo bağlamını) okuyup bulguları yazar. Bu, app/review.py'deki
                          review_diff'in kendisidir; hiçbir şeyi değişmez.
    2. Doğrulayıcı ajan : inceleyicinin bulgularını tek tek koda karşı kontrol eder, kanıtı olmayanları eler.

Neden: yeni test setinde ana modelin asıl sorunu yanlış alarm (Bölüm 1'de 47 bulgudan 28'i yanlış). Aynı model, bulgu
yazmak yerine "bu iddia kodla destekleniyor mu?" sorusunu cevaplarken daha seçici olabilir. Ajanlar ayrı sistem
istemleriyle çalışır ve birbirinin çıktısını görür; araç çağırma ya da kod çalıştırma yoktur (güvenlik: PR içeriği
modele girer, istem enjeksiyonuyla bir şey çalıştırtılamaz).

Doğrulayıcı yalnızca ELER, yeni bulgu eklemez ve bulguları değiştirmez. Bir hata olursa (zaman aşımı, bozuk JSON)
inceleme doğrulamasız devam eder: doğrulama bir iyileştirmedir, incelemeyi engellememeli.
"""

import logging

from pydantic import BaseModel, Field

from app.llm import LLMClient
from app.review import Finding, ReviewResult, annotate_diff
from app.validate import Rejected

logger = logging.getLogger(__name__)

REASON_VERIFIER = "doğrulayıcı ajan"


class Verdict(BaseModel):
    # Gerekçe karardan ÖNCE: model önce kanıtı yazıp sonra karar verir
    index: int = Field(description="Bulgunun listedeki numarası (1'den başlar)")
    reason: str = Field(description="Kodda neyi kontrol ettiğin ve gördüğün, 1-2 cümle, Türkçe; satır numarası ver")
    keep: bool = Field(description="Bulgu kodla destekleniyorsa true, değilse false")


class VerifyResult(BaseModel):
    verdicts: list[Verdict]


VERIFIER_SYSTEM_PROMPT = """Sen bir kod incelemesinin doğrulayıcısısın. Başka bir inceleyici, bir GitHub pull request'i için bulgular yazdı.
Bu bulguların bir kısmı yanlış alarm olabilir. Görevin her bulguyu koda karşı tek tek kontrol etmek.

Her bulgu için şunlara bak:
- Bulgunun anlattığı sorun, gösterilen satırda gerçekten var mı? Satırı ve çevresini dikkatle oku.
- Sorun kodun başka bir yerinde zaten önlenmiş mi? (önceki bir kontrol, try/except, doğrulama, varsayılan değer)
- Depo bağlamı verildiyse: bulgu, çağrılan fonksiyonun gerçek davranışıyla uyuşuyor mu?
- Bulgu somut bir hata, güvenlik, performans ya da önemli okunabilirlik sorunu mu; yoksa zevk meselesi ya da kodda
  dayanağı olmayan bir tahmin mi ("şu olabilir" deyip hangi durumda olacağını gösteremeyen)?
- Aynı sorunu listede daha önceki bir bulgu zaten anlatıyorsa bu bir tekrardır.

Kararını kanıta göre ver:
- keep=true: kod bu sorunu gerçekten taşıyor ve bunu bir satıra dayandırabiliyorsun.
- keep=false: bulgu kodla çelişiyor, sorun başka yerde önlenmiş, kodda dayanağı yok, stil yorumu ya da tekrar.
Gerçek bir hatayı elemek de zararlıdır: bulgu kodla destekleniyorsa, emin olmadığın ayrıntılar olsa bile tut.

Listedeki HER bulgu için bir karar yaz; "index" bulgunun listedeki numarası olsun. "reason" alanını Türkçe yaz."""


def build_verify_prompt(diff: str, findings: list[Finding], context: str | None = None) -> str:
    """Doğrulayıcının kullanıcı mesajı: (bağlam), numaralı diff, numaralı bulgu listesi."""
    parts = ["Aşağıdaki pull request için inceleyicinin bulgularını doğrula."]
    if context:
        parts += ["## İlgili depo kodu (yalnızca bağlam; PR'da değişmedi)", context]
    parts += ["## Diff", f"```diff\n{annotate_diff(diff)}\n```", "## İnceleyicinin bulguları"]
    for i, f in enumerate(findings, 1):
        parts.append(
            f"{i}. `{f.file}:{f.line}` [{f.category.value}, {f.severity.value}] {f.title}\n"
            f"   {f.explanation}"
        )
    return "\n\n".join(parts)


def apply_verdicts(result: ReviewResult, verify: VerifyResult) -> tuple[ReviewResult, list[Rejected]]:
    """keep=false denen bulguları eler. Kararı olmayan bulgu (model atlamışsa) tutulur; geçersiz numaralar yok sayılır.
    Aynı numaraya iki karar yazılmışsa ilki geçerlidir."""
    verdicts: dict[int, Verdict] = {}
    for v in verify.verdicts:
        verdicts.setdefault(v.index, v)
    kept, rejected = [], []
    for i, f in enumerate(result.findings, 1):
        v = verdicts.get(i)
        if v is None or v.keep:
            kept.append(f)
        else:
            rejected.append(Rejected(f, f"{REASON_VERIFIER}: {v.reason.strip()}"))
    return ReviewResult(summary=result.summary, findings=kept), rejected


async def verify_findings(
    diff: str, result: ReviewResult, llm: LLMClient, context: str | None = None
) -> tuple[ReviewResult, list[Rejected]]:
    """Doğrulayıcı ajanı çalıştırır. Bulgu yoksa model çağrılmaz; hata olursa bulgular olduğu gibi kalır."""
    if not result.findings:
        return result, []
    try:
        verify = await llm.generate_json(
            VERIFIER_SYSTEM_PROMPT, build_verify_prompt(diff, result.findings, context), VerifyResult
        )
    except Exception:
        logger.exception("Doğrulayıcı ajan çalışmadı, bulgular doğrulamasız yazılacak")
        return result, []
    return apply_verdicts(result, verify)
