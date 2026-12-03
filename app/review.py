"""İnceleme motoru: diff'i alır, LLM'e inceletir, bulguları döndürür.

Bu modül GitHub'dan bağımsızdır. Webhook da, değerlendirme scriptleri (eval/) de
aynı `review_diff` fonksiyonunu çağırır.
"""

import re
from enum import Enum

from pydantic import BaseModel, Field

from app.llm import LLMClient


# ---------------------------------------------------------------------------
# Bulgu şeması: LLM çıktısı ve veri setindeki doğru cevaplar aynı alanları kullanır
# ---------------------------------------------------------------------------
class Category(str, Enum):
    BUG_RISK = "bug_risk"
    SECURITY = "security"
    PERFORMANCE = "performance"
    READABILITY = "readability"


class Severity(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Finding(BaseModel):
    file: str = Field(description="Bulgunun olduğu dosyanın yolu, diff'te yazdığı gibi (örn. app/main.py)")
    line: int = Field(description="Sorunlu satırın yeni dosyadaki numarası (diff'te satırın solunda yazan sayı)")
    category: Category
    severity: Severity
    title: str = Field(description="Sorunun tek cümlelik başlığı")
    explanation: str = Field(description="Sorunun neden problem olduğu, 1-3 cümle")
    suggestion: str = Field(description="Nasıl düzeltilebileceği, kısa ve somut")


class ReviewResult(BaseModel):
    summary: str = Field(description="PR'ın genel değerlendirmesi, 1-2 cümle")
    findings: list[Finding]


# ---------------------------------------------------------------------------
# 1. aşama: diff ayrıştırma (satır numaralarını ekle)
# ---------------------------------------------------------------------------
_HUNK_HEADER = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def annotate_diff(diff: str) -> str:
    """Diff'teki her satırın soluna yeni dosyadaki satır numarasını yazar.

    LLM'ler hunk başlıklarından (@@ -1,3 +1,5 @@) satır saymakta zorlanır; numaraları
    hazır verince bulgulardaki satır numaraları çok daha doğru olur.
    Silinen satırlar (-) yeni dosyada olmadığı için numarasız kalır.
    """
    out = []
    new_line = None  # None: dosya başlığındayız, henüz bir hunk içinde değiliz
    for line in diff.splitlines():
        hunk = _HUNK_HEADER.match(line)
        if hunk:
            new_line = int(hunk.group(1))
            out.append(line)
        elif line.startswith("diff --git"):
            new_line = None
            out.append(line)
        elif new_line is None or line.startswith("\\"):
            out.append(line)  # dosya başlığı veya "\ No newline at end of file"
        elif line.startswith("-"):
            out.append(f"{'':>5} {line}")
        else:  # eklenen (+) veya değişmeyen ( ) satır
            out.append(f"{new_line:>5} {line}")
            new_line += 1
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 4. aşama: LLM analizi
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """Sen deneyimli bir Python kod inceleyicisisin. Sana bir GitHub pull request'inin diff'i verilecek.

Görevin, PR'da EKLENEN veya DEĞİŞTİRİLEN satırlardaki (+ ile başlayanlar) gerçek sorunları bulmak.
Her bulguyu şu dört kategoriden birine koy:
- bug_risk: hatalı mantık, yakalanmayan hata, None/sınır durumu, yanlış tip, yarış durumu
- security: injection, gizli bilgi sızıntısı, güvensiz deserialization, yetki kontrolü eksikliği
- performance: gereksiz döngü/sorgu, N+1, büyük veride verimsiz algoritma, kaynak sızıntısı
- readability: anlaşılması zor kod, yanıltıcı isimler, tekrar eden kod (sadece gerçekten önemliyse)

Kurallar:
- Sadece gerçekten var olan sorunları raporla. Emin değilsen raporlama; yanlış alarm, kaçırılan hatadan daha kötüdür.
- Silinen satırlar (-) veya değişmeyen satırlar hakkında bulgu yazma.
- "line" alanına diff'te satırın solunda yazan numarayı yaz.
- Zevk meselesi olan stil yorumları (boşluk, tırnak tipi vb.) yapma.
- En fazla 10 bulgu yaz, en önemlilerden başla.
- Sorun yoksa "findings" boş liste olsun.
- title, explanation, suggestion ve summary alanlarını Türkçe yaz."""


CONTEXT_INTRO = """Diff'ten önce, değişen kodla ilgili depodaki kod parçaları veriliyor (RAG).

## İlgili depo kodu (yalnızca bağlam)
Bu kodlar PR'da DEĞİŞMEDİ; onlara bulgu yazma. Diff'teki satırları değerlendirirken kullan: çağrılan fonksiyon
None dönebilir mi, argümanların sırası ve anlamı doğru mu, aynı türdeki kodda olan bir kontrol (yetki, doğrulama)
burada eksik mi, çağrılan yardımcı fonksiyon güvensiz bir şey yapıyor mu? Bulguyu yine diff'teki satıra yaz;
açıklamada hangi bağlam koduna dayandığını belirt."""


def build_review_prompt(diff: str, context: str | None = None) -> str:
    """Modele giden kullanıcı mesajı. Eğitim verisi de bu fonksiyonla üretilir; böylece
    ince ayarlı model eğitimde gördüğü biçimin aynısıyla çağrılır.

    context: RAG'ın getirdiği depo kodu. Verilmezse mesaj İP2'deki ile birebir aynıdır
    (RAG'sız ölçümler ve ince ayarlı modelin eğitim formatı değişmesin diye)."""
    diff_block = f"```diff\n{annotate_diff(diff)}\n```"
    if not context:
        return f"Aşağıdaki pull request diff'ini incele:\n\n{diff_block}"
    return f"Aşağıdaki pull request diff'ini incele. {CONTEXT_INTRO}\n\n{context}\n\n## Diff\n{diff_block}"


async def review_diff(diff: str, llm: LLMClient, context: str | None = None) -> ReviewResult:
    return await llm.generate_json(SYSTEM_PROMPT, build_review_prompt(diff, context), ReviewResult)


# ---------------------------------------------------------------------------
# Sonucu GitHub yorumuna çevirme
# ---------------------------------------------------------------------------
CATEGORY_LABELS = {
    Category.BUG_RISK: "Hata riski",
    Category.SECURITY: "Güvenlik",
    Category.PERFORMANCE: "Performans",
    Category.READABILITY: "Okunabilirlik",
}
SEVERITY_ICONS = {Severity.HIGH: "🔴", Severity.MEDIUM: "🟠", Severity.LOW: "🟡"}
SEVERITY_ORDER = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}


def format_review_comment(
    result: ReviewResult, repo_full_name: str, head_sha: str, model_name: str, duration_s: float,
    rejected_count: int = 0,
) -> str:
    lines = ["## 🤖 PR İnceleme Asistanı", "", f"**Özet:** {result.summary}", ""]

    if not result.findings:
        lines.append("✅ Bu PR'da bir sorun bulunmadı.")
    else:
        lines.append(f"**{len(result.findings)} bulgu:**")
        lines.append("")
        for f in sorted(result.findings, key=lambda x: SEVERITY_ORDER[x.severity]):
            link = f"https://github.com/{repo_full_name}/blob/{head_sha}/{f.file}#L{f.line}"
            lines += [
                f"### {SEVERITY_ICONS[f.severity]} [{CATEGORY_LABELS[f.category]}] {f.title}",
                f"[`{f.file}:{f.line}`]({link})",
                "",
                f.explanation,
                "",
                f"**Öneri:** {f.suggestion}",
                "",
            ]

    footer = f"Model: `{model_name}` · Commit: `{head_sha[:7]}` · Süre: {duration_s:.1f} sn"
    if rejected_count:
        footer += f" · Doğrulama: {rejected_count} bulgu elendi"
    lines += ["---", f"<sub>{footer}</sub>"]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Satır içi (inline) inceleme: özet + her bulgu için ilgili satıra bir yorum
# ---------------------------------------------------------------------------
SEVERITY_LABELS = {Severity.HIGH: "yüksek", Severity.MEDIUM: "orta", Severity.LOW: "düşük"}


def format_inline_comment(f: Finding) -> str:
    """Tek bir bulgunun, kodda ilgili satırın altına düşecek yorumu."""
    return "\n".join([
        f"{SEVERITY_ICONS[f.severity]} **{CATEGORY_LABELS[f.category]}** · önem: {SEVERITY_LABELS[f.severity]}",
        f"**{f.title}**",
        "",
        f.explanation,
        "",
        f"**Öneri:** {f.suggestion}",
    ])


def inline_comments(result: ReviewResult) -> list[dict]:
    """GitHub review API'sinin beklediği yorum listesi (önem derecesine göre sıralı).

    Bulgular önce doğrulama katmanından geçmiş olmalı: satır, PR'da eklenen bir satır olmalı.
    """
    return [
        {"path": f.file, "line": f.line, "side": "RIGHT", "body": format_inline_comment(f)}
        for f in sorted(result.findings, key=lambda x: (SEVERITY_ORDER[x.severity], x.file, x.line))
    ]


def format_review_summary(
    result: ReviewResult, model_name: str, head_sha: str, duration_s: float, rejected_count: int = 0
) -> str:
    """İncelemenin üst kısmı: özet ve bulguların kısa listesi. Ayrıntılar satır yorumlarındadır."""
    lines = ["## 🤖 PR İnceleme Asistanı", "", f"**Özet:** {result.summary}", ""]
    lines.append(f"**{len(result.findings)} bulgu** ilgili satırların yanına yorum olarak yazıldı:")
    lines.append("")
    for f in sorted(result.findings, key=lambda x: (SEVERITY_ORDER[x.severity], x.file, x.line)):
        lines.append(f"- {SEVERITY_ICONS[f.severity]} [{CATEGORY_LABELS[f.category]}] {f.title} — `{f.file}:{f.line}`")
    footer = f"Model: `{model_name}` · Commit: `{head_sha[:7]}` · Süre: {duration_s:.1f} sn"
    if rejected_count:
        footer += f" · Doğrulama: {rejected_count} bulgu elendi"
    lines += ["", "---", f"<sub>{footer}</sub>"]
    return "\n".join(lines)
