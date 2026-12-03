"""Her PR'da diff'le ilgili repo kodunu bulur ve prompta eklenecek bağlam metnini üretir.

İki yoldan getirir (docs/architecture.md §5, aşama 3):
1. Yapısal getirme (önce bu): isimler üzerinden kesin ilişkiler
   - çağrılan: diff'te çağrılan fonksiyonun tanımı ("get_user(...)" → users.py'deki get_user)
   - sınıf: değişen metodun sınıfı (sınıf değişkenleri, diğer metotların imzaları)
   - çağıran: değişen fonksiyonu repoda çağıran yerler
2. Vektör benzerliği: değişen koda anlamca en çok benzeyen parçalar. Reponun alışkanlıklarını yakalar;
   ör. diğer admin endpoint'lerinin hepsinde @require_admin olduğunu görmek.

Sonuç bir token bütçesine sığdırılır: çok bağlam küçük modeli şaşırtabilir (SWE-PRBench makalesinde
denenen modellerin hepsi bağlam arttıkça kötüleşti), bu yüzden kesin ilişkiler önce gelir.
"""

import builtins
import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from app.rag.chunker import Chunk, chunk_source, chunks_overlapping
from app.rag.embedder import OllamaEmbedder
from app.rag.store import Store
from app.review import _HUNK_HEADER

REASON_CALLEE = "diff'te çağrılıyor"
REASON_CLASS = "değişen metodun sınıfı"
REASON_CALLER = "değişen fonksiyonu çağırıyor"
REASON_SIMILAR = "benzer kod"

PER_NAME = 2          # bir isim için en fazla kaç tanım/çağıran
SIMILAR_K = 3         # vektör aramasından en fazla kaç parça
SIMILAR_MIN = 0.55    # bunun altındaki benzerlikler alınmaz
CHARS_PER_TOKEN = 3.5
MAX_ITEM_SHARE = 0.4  # tek bir parça bütçenin en fazla bu kadarını kaplayabilir; uzunsa kesilir

# Her yerde çağrılan, tanımını getirmenin anlamı olmayan isimler
_COMMON = set(dir(builtins)) | {
    "append", "extend", "insert", "pop", "remove", "get", "items", "keys", "values", "update", "setdefault",
    "format", "join", "split", "rsplit", "strip", "lstrip", "rstrip", "lower", "upper", "replace", "startswith",
    "endswith", "encode", "decode", "read", "write", "close", "open", "copy", "add", "discard", "sort", "count",
    "index", "find", "info", "debug", "warning", "error", "exception", "now", "today", "dumps", "loads",
    "super", "self", "cls",
}
_CALL_ON_LINE = re.compile(r"@?([A-Za-z_][A-Za-z0-9_]*)\s*\(|@([A-Za-z_][A-Za-z0-9_]*)")


@dataclass
class ContextItem:
    chunk: Chunk
    reason: str
    detail: str = ""        # ör. çağrılan isim ya da benzerlik puanı
    truncated: bool = False


@dataclass
class RetrievedContext:
    items: list[ContextItem] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)   # değişen parçaların adları (açıklama için)
    tokens: int = 0

    def render(self) -> str:
        """Prompta eklenecek metin. Satır numarası verilmez: model bağlam satırlarına yorum yazmasın."""
        parts = []
        for it in self.items:
            c = it.chunk
            head = f"### {c.file}:{c.start_line}-{c.end_line} · {c.name} — {it.reason}"
            if it.detail:
                head += f" ({it.detail})"
            parts.append(f"{head}\n```python\n{_body(it)}\n```")
        return "\n\n".join(parts)


def _body(it: ContextItem) -> str:
    return it.chunk.code if not it.truncated else _truncate(it.chunk.code)


def _truncate(code: str, keep: int = 25) -> str:
    lines = code.splitlines()
    return "\n".join(lines[:keep] + ["    # ... (kısaltıldı)"]) if len(lines) > keep else code


def _tokens(text: str) -> int:
    return int(len(text) / CHARS_PER_TOKEN) + 1


def added_line_texts(diff: str) -> dict[str, dict[int, str]]:
    """Dosya → {yeni satır numarası: eklenen satırın metni}. Numaralar review.annotate_diff ile aynı."""
    files: dict[str, dict[int, str]] = {}
    current, new_line = None, None
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            current, new_line = None, None
            continue
        hunk = _HUNK_HEADER.match(line)
        if hunk:
            new_line = int(hunk.group(1))
            continue
        if new_line is None:
            if line.startswith("+++ "):
                path = line[4:].split("\t")[0].strip()
                current = path[2:] if path.startswith("b/") else None
                if current:
                    files.setdefault(current, {})
            continue
        if line.startswith("\\") or line.startswith("-"):
            continue
        if line.startswith("+") and current:
            files[current][new_line] = line[1:]
        new_line += 1
    return files


def _names_on_lines(texts: list[str]) -> list[str]:
    names = []
    for t in texts:
        code = t.split("#", 1)[0]
        for m in _CALL_ON_LINE.finditer(code):
            names.append(m.group(1) or m.group(2))
    return list(dict.fromkeys(n for n in names if n not in _COMMON and not n.startswith("__")))


def _imported_modules(source: str) -> set[str]:
    """`from shop.users import get_user` → {"shop.users", "users"}; `import db` → {"db"}."""
    mods = set()
    for m in re.finditer(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.,\s]+))", source, re.M):
        for name in (m.group(1) or m.group(2) or "").split(","):
            name = name.strip().split(" as ")[0].strip(". ")
            if name:
                mods.add(name)
                mods.add(name.rsplit(".", 1)[-1])
    return mods


def _module_of(path: str) -> set[str]:
    """`shop/users.py` → {"shop.users", "users"}; `shop/__init__.py` → {"shop.__init__", "shop"}."""
    p = PurePosixPath(path).with_suffix("")
    return {".".join(p.parts), p.parent.name if p.name == "__init__" else p.name}


def retrieve(
    diff: str,
    head_files: dict[str, str],
    store: Store,
    embedder: OllamaEmbedder | None,
    repo: str,
    commit: str,
    token_budget: int = 2000,
    min_similarity: float = SIMILAR_MIN,
) -> RetrievedContext:
    """diff: PR'ın diff'i. head_files: değişen .py dosyalarının PR'daki yeni hali (yoksa sadece diff kullanılır).
    store: `commit` (PR'ın base'i) için indekslenmiş repo. embedder None ise vektör araması yapılmaz."""
    added = added_line_texts(diff)
    changed_files = {f for f in added if f.endswith(".py")}

    # 1. Değişen parçalar ve diff'te çağrılan isimler
    changed: list[Chunk] = []
    line_names: list[str] = []
    other_names: list[str] = []
    imports: dict[str, set[str]] = {}
    for path in sorted(changed_files):
        lines = added[path]
        line_names += _names_on_lines(list(lines.values()))
        source = head_files.get(path)
        if source is not None:
            hit = chunks_overlapping(chunk_source(path, source), set(lines))
            changed += hit
            for c in hit:
                other_names += [n for n in c.calls if n not in _COMMON]
            imports[path] = _imported_modules(source)
    changed_keys = {c.key for c in changed}
    own_names = {c.short_name for c in changed}
    names = [n for n in dict.fromkeys(line_names + other_names) if n not in own_names]

    candidates: list[ContextItem] = []

    def is_old_version(c: Chunk) -> bool:
        # base'deki eski hali: diff zaten gösteriyor, bağlama eklenmez
        return c.key in changed_keys

    def import_bonus(c: Chunk) -> int:
        mods = _module_of(c.file)
        return 0 if any(mods & imp for imp in imports.values()) else 1

    # 2a. Çağrılanlar: önce eklenen satırlardaki isimler, sonra değişen fonksiyonların diğer çağrıları
    for name in names:
        defs = [c for c in store.by_name(repo, commit, name) if not is_old_version(c) and c.kind != "module"]
        defs.sort(key=lambda c: (import_bonus(c), c.kind == "class", c.file))
        candidates += [ContextItem(c, REASON_CALLEE, name) for c in defs[:PER_NAME]]

    # 2b. Değişen metodun sınıfı
    for c in changed:
        if c.kind == "method":
            cls = c.name.split(".")[0]
            for k in store.by_name(repo, commit, cls):
                if k.kind == "class" and k.file == c.file:
                    candidates.append(ContextItem(k, REASON_CLASS, cls))

    # 2c. Çağıranlar
    for c in changed:
        if c.kind in {"function", "method"}:
            callers = [x for x in store.callers(repo, commit, c.short_name) if not is_old_version(x)]
            candidates += [ContextItem(x, REASON_CALLER, c.short_name) for x in callers[:PER_NAME]]

    # 3. Vektör benzerliği: değişen parçaların kodu (yoksa eklenen satırlar) sorgu olur
    if embedder is not None:
        query = "\n\n".join(c.code for c in changed) or "\n".join(
            t for f in sorted(changed_files) for t in added[f].values()
        )
        if query.strip():
            for c, score in store.nearest(repo, commit, embedder.embed_query(query), SIMILAR_K + 6):
                if score >= min_similarity and not is_old_version(c) and c.kind != "module":
                    candidates.append(ContextItem(c, REASON_SIMILAR, f"benzerlik {score:.2f}"))

    # 4. Tekrarları at, bütçeye sığdır (sıra = öncelik)
    ctx = RetrievedContext(changed=[c.name for c in changed])
    seen: set[str] = set()
    similar = 0
    max_item = int(token_budget * MAX_ITEM_SHARE)
    for it in candidates:
        if it.chunk.key in seen or (it.reason == REASON_SIMILAR and similar >= SIMILAR_K):
            continue
        cost = _tokens(it.chunk.code)
        if cost > max_item:
            it.truncated = True
            cost = _tokens(_truncate(it.chunk.code))
        if ctx.tokens + cost > token_budget:
            continue
        similar += it.reason == REASON_SIMILAR
        seen.add(it.chunk.key)
        ctx.items.append(it)
        ctx.tokens += cost
    return ctx
