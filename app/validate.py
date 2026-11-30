"""Doğrulama katmanı: modelin bulgularını PR'a yazmadan önce diff ile karşılaştırıp eler.

Model JSON şemasına uysa bile üç tür hata yapabilir:
  1. Diff'te olmayan bir dosyaya bulgu yazmak (yolu yanlış ya da eksik yazmak, dosya uydurmak)
  2. PR'da eklenmemiş bir satıra bulgu yazmak (değişmeyen ya da silinen satır, dosyada olmayan numara)
  3. Aynı bulguyu tekrar tekrar yazmak (küçük modellerde görülen tekrar döngüsü)

Bu katman sadece BİÇİM ve TUTARLILIK kontrolü yapar: bulgunun içeriğinin doğru olup olmadığına
karar vermez. Elenen bulgular kaybolmaz; nedenleriyle birlikte döndürülür (log ve yorum notu için).

Ayrıca satır içi (inline) PR yorumları için ön şarttır: GitHub sadece diff'te görünen satırlara
yorum kabul eder; tek bir geçersiz satır bütün incelemeyi reddettirir.
"""

from dataclasses import dataclass

from app.review import _HUNK_HEADER, SEVERITY_ORDER, Finding, ReviewResult

REASON_FILE = "dosya bu PR'da yok"
REASON_LINE = "satır bu PR'da eklenmemiş"
REASON_DUPLICATE = "aynı satırda aynı kategoride tekrar"


@dataclass
class Rejected:
    finding: Finding
    reason: str


def added_lines(diff: str) -> dict[str, set[int]]:
    """Her dosya için PR'da EKLENEN (+) satırların yeni dosyadaki numaraları.

    Satır sayımı review.annotate_diff ile aynıdır: modelin gördüğü numaralar bunlardır.
    Silinen dosyalar (+++ /dev/null) listeye girmez; onlara yorum yazılamaz.
    """
    files: dict[str, set[int]] = {}
    current: str | None = None
    new_line: int | None = None  # None: dosya başlığındayız, henüz bir hunk içinde değiliz

    for line in diff.splitlines():
        if line.startswith("diff --git "):
            current, new_line = None, None
            continue
        hunk = _HUNK_HEADER.match(line)
        if hunk:
            new_line = int(hunk.group(1))
            continue
        if new_line is None:  # dosya başlığı: yeni dosyanın yolunu "+++ b/..." satırından al
            if line.startswith("+++ "):
                path = line[4:].split("\t")[0].strip()
                current = path[2:] if path.startswith("b/") else None
                if current:
                    files.setdefault(current, set())
            continue
        if line.startswith("\\") or line.startswith("-"):
            continue  # "\ No newline at end of file" ya da silinen satır: yeni dosyada yok
        if line.startswith("+") and current:
            files[current].add(new_line)
        new_line += 1  # eklenen ya da değişmeyen satır
    return files


def _resolve_file(name: str, files: dict[str, set[int]]) -> str | None:
    """Modelin yazdığı dosya yolunu diff'teki gerçek yolla eşleştirir.

    Model bazen yolu eksik ("refunds.py") ya da önekli ("b/app/x.py", "./app/x.py") yazar.
    Tek anlamlı bir eşleşme varsa düzeltilir, yoksa None döner.
    """
    name = name.strip()
    for prefix in ("./", "a/", "b/", "/"):
        if name.startswith(prefix):
            name = name[len(prefix):]
    if name in files:
        return name
    matches = [p for p in files if p.endswith("/" + name)]
    if len(matches) == 1:
        return matches[0]
    if not matches and len(files) == 1:
        return next(iter(files))  # diff'te tek dosya var: model başka bir dosyayı kastetmiş olamaz
    return None


def validate_result(result: ReviewResult, diff: str) -> tuple[ReviewResult, list[Rejected]]:
    """Geçerli bulguları içeren yeni bir sonuç ve elenen bulguların listesini döndürür."""
    files = added_lines(diff)
    kept: list[Finding] = []
    rejected: list[Rejected] = []
    index: dict[tuple, int] = {}  # (dosya, satır, kategori) -> kept içindeki yeri

    for f in result.findings:
        path = _resolve_file(f.file, files)
        if path is None:
            rejected.append(Rejected(f, REASON_FILE))
            continue
        if path != f.file:
            f = f.model_copy(update={"file": path})
        if f.line not in files[path]:
            rejected.append(Rejected(f, REASON_LINE))
            continue

        key = (path, f.line, f.category)
        if key in index:
            # Tekrar: önem derecesi yüksek olan kalır
            i = index[key]
            if SEVERITY_ORDER[f.severity] < SEVERITY_ORDER[kept[i].severity]:
                kept[i], f = f, kept[i]
            rejected.append(Rejected(f, REASON_DUPLICATE))
            continue
        index[key] = len(kept)
        kept.append(f)

    return ReviewResult(summary=result.summary, findings=kept), rejected
