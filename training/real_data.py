"""Gerçek hata kayıtlarını (SWE-rebench, SWE-smith-py) botun göreceği PR'lara çevirir. Plan: docs/v5-veri-plani.md

Neden yamanın kendisi PR olarak kullanılmıyor? Hata ekleyen yamada silinen satır doğru koddur; cevap diff'te görünür.
Düzeltme yamasının tersi ise "kontrolü silen" yapay PR'lar üretir. Onun yerine:
    base = hatalı fonksiyonun HİÇ olmadığı repo
    head = fonksiyonun hatalı haliyle eklendiği repo
Böylece diff yalnızca eklenen satırlardan oluşur ve model hatayı kodun kendisinden bulmak zorunda kalır.
Aynı işlem düzeltilmiş fonksiyonla yapılınca karşıt çift ("sorun yok" örneği) elde edilir.

Etiket satırı yamadan gelir: hatalı ve doğru hal karşılaştırılır, farklı olan satır etiketlenir. Düzeltme yalnızca satır
ekliyorsa (eksik kontrol) etiket, eksik satırın geleceği yerden sonraki satırdır ve kind="missing" olur.
Açıklama metinleri burada YAZILMAZ (öğretmen modelin işi). Depo kodu yalnızca metin olarak okunur, çalıştırılmaz.

Kullanım (proje klasöründen; Ollama'da nomic-embed-text gerekli):
    .venv/Scripts/python.exe training/real_data.py --count     # sadece dönüştür ve parça say
    .venv/Scripts/python.exe training/real_data.py             # bağlamı da getir
"""

import argparse
import ast
import difflib
import hashlib
import json
import re
import sqlite3
import sys
import time
import warnings
from array import array
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "eval")]

from build_testset import make_diff  # noqa: E402

from app.rag.chunker import Chunk, chunk_source  # noqa: E402
from app.rag.embedder import MAX_CHARS, OllamaEmbedder  # noqa: E402
from app.rag.indexer import index_files, python_files_from_tarball  # noqa: E402
from app.rag.retriever import _COMMON, retrieve  # noqa: E402
from app.rag.store import MemoryStore  # noqa: E402
from app.review import build_review_prompt  # noqa: E402
from app.validate import added_lines  # noqa: E402

RAW = ROOT / "training" / "data_v5_raw"
MAX_FUNCTIONS = 3       # bir PR'a eklenen fonksiyon
MAX_LABELS = 3          # birbirinden uzak hata yeri
MAX_FUNCTION_LINES = 120
MERGE_GAP = 3           # bu kadar yakın değişiklikler tek hata sayılır (puanlamadaki ±3 ile aynı)
TEST_PATH = re.compile(r"(^|/)(tests?|testing)/|(^|/)test_|_test\.py$|(^|/)conftest\.py$")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class Skip(Exception):
    """Kayıt eğitim örneğine çevrilemiyor; mesaj nedenidir (istatistikte sayılır)."""


@dataclass
class Label:
    file: str
    line: int        # head (hatalı) dosyadaki satır
    kind: str        # changed | missing
    function: str
    buggy: list[str]  # hatalı satırlar
    clean: list[str]  # düzeltmedeki karşılıkları


# ------------------------------------------------------------------------------------------------ yama
def split_patch(patch: str) -> dict[str, str]:
    """{dosya yolu: o dosyanın yaması}. Yeniden adlandırma ve ikili dosya desteklenmez."""
    parts = {}
    for part in re.split(r"(?=^diff --git )", patch.replace("\r\n", "\n"), flags=re.M):
        m = re.match(r"diff --git a/(\S+) b/(\S+)\n", part)
        if not m:
            continue
        if m[1] != m[2]:
            raise Skip("dosya yeniden adlandırılmış")
        parts[m[1]] = part
    return parts


def apply_patch(text: str, part: str) -> str:
    """Tek dosyalık yamayı uygular. Eski taraf dosyayla birebir uymuyorsa ValueError."""
    src, out, pos = text.split("\n"), [], 0
    lines, i = part.split("\n"), 0
    while i < len(lines):
        m = HUNK.match(lines[i])
        i += 1
        if not m:
            continue
        old_n = int(m[2]) if m[2] is not None else 1
        new_n = int(m[4]) if m[4] is not None else 1
        start = int(m[1]) - 1 if old_n else int(m[1])
        out += src[pos:start]
        pos = start
        while old_n > 0 or new_n > 0:
            ln = lines[i]
            i += 1
            if ln.startswith("\\"):
                continue
            if ln.startswith("+"):
                out.append(ln[1:])
                new_n -= 1
                continue
            if src[pos] != ln[1:]:
                raise ValueError(f"yama uymuyor, satır {pos + 1}")
            if not ln.startswith("-"):
                out.append(ln[1:])
                new_n -= 1
            old_n -= 1
            pos += 1
    return "\n".join(out + src[pos:])


# ------------------------------------------------------------------------------------------- hata yeri
def docstring_lines(source: str) -> set[int]:
    with warnings.catch_warnings():  # eski koddaki "\d" gibi kaçışlar uyarı basmasın
        warnings.simplefilter("ignore")
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError, RecursionError):
            raise Skip("ast ile ayrıştırılamadı") from None
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                found.update(range(first.lineno, first.end_lineno + 1))
    return found


def _functions(path: str, source: str) -> dict[int, Chunk]:
    """satır numarası → o satırı içeren fonksiyon/metot"""
    return {n: c for c in chunk_source(path, source) if c.kind in ("function", "method")
            for n in range(c.start_line, c.end_line + 1)}


class _SortOperands(ast.NodeTransformer):
    """1 + x ile x + 1 aynı sayılsın. Yalnızca bir taraf sayıysa: metin ve liste toplamında sıra önemlidir."""

    def visit_BinOp(self, node):
        self.generic_visit(node)
        number = any(isinstance(x, ast.Constant) and type(x.value) in (int, float) for x in (node.left, node.right))
        if number and isinstance(node.op, (ast.Add, ast.Mult)):
            node.left, node.right = sorted((node.left, node.right), key=ast.dump)
        return node


def same_meaning(a: str, b: str) -> bool:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return ast.dump(_SortOperands().visit(ast.parse(a))) == ast.dump(_SortOperands().visit(ast.parse(b)))
        except (SyntaxError, ValueError, RecursionError):
            return False  # parça tek başına geri alınınca bozuluyorsa gerçek bir değişikliktir


def drop_moves(labels: list[Label]) -> list[Label]:
    """Yer değiştiren kod iki fark üretir (bir yerde fazla, bir yerde eksik) ama tek hatadır: ilki kalır."""
    kept: list[Label] = []
    for lb in labels:
        bug, fix = ({x.strip() for x in part} for part in (lb.buggy, lb.clean))
        if not any(k.function == lb.function and bug <= {x.strip() for x in k.clean} and fix <= {x.strip() for x in k.buggy}
                   for k in kept):
            kept.append(lb)
    return kept


def find_labels(path: str, buggy: str, clean: str) -> list[Label]:
    b, c = buggy.split("\n"), clean.split("\n")
    b_doc, c_doc = docstring_lines(buggy), docstring_lines(clean)
    b_fn, c_fn = _functions(path, buggy), _functions(path, clean)
    b_names = {x.name for x in b_fn.values()}

    def code(lines, doc, i):  # 0 tabanlı i: gerçek kod satırı mı?
        s = lines[i].strip()
        return bool(s) and not s.startswith("#") and i + 1 not in doc

    labels: list[Label] = []
    for tag, b1, b2, c1, c2 in difflib.SequenceMatcher(None, b, c, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        bl, cl = [i for i in range(b1, b2) if code(b, b_doc, i)], [i for i in range(c1, c2) if code(c, c_doc, i)]
        if not bl and not cl:
            continue  # yalnızca yorum, docstring veya boşluk
        if "".join(b[i].strip() for i in bl) == "".join(c[i].strip() for i in cl):
            continue  # yalnızca biçim (satır bölme, girinti)
        if all(b[i].strip().startswith(("import ", "from ")) for i in bl) and \
                all(c[i].strip().startswith(("import ", "from ")) for i in cl):
            continue  # yalnızca import
        if same_meaning(buggy, "\n".join(b[:b1] + c[c1:c2] + b[b2:])):
            continue  # kod değişmiş ama anlamı aynı
        if bl:
            at, kind = bl[0], "changed"
        else:
            # Düzeltme yepyeni bir fonksiyon ekliyorsa hatalı dosyada işaret edilecek bir yer yok
            owner = c_fn.get(cl[0] + 1)
            if owner is not None and owner.name not in b_names:
                continue
            owner_b = next((x for x in b_fn.values() if owner is not None and x.name == owner.name), None)
            if owner_b is None:
                raise Skip("fonksiyon dışında değişiklik")
            inside = [i for i in range(b1, owner_b.end_line) if code(b, b_doc, i)]
            before = [i for i in range(owner_b.start_line - 1, min(b1, owner_b.end_line)) if code(b, b_doc, i)]
            if not inside and not before:
                raise Skip("eksik satırın yeri belirsiz")
            at, kind = (inside[0] if inside else before[-1]), "missing"
        fn = b_fn.get(at + 1)
        if fn is None:
            raise Skip("fonksiyon dışında değişiklik")
        prev = labels[-1] if labels else None
        if prev and prev.function == fn.name and at + 1 - prev.line <= MERGE_GAP + len(prev.buggy):
            prev.buggy += [b[i] for i in bl]
            prev.clean += [c[i] for i in cl]
            continue
        labels.append(Label(path, at + 1, kind, fn.name, [b[i] for i in bl], [c[i] for i in cl]))
    return drop_moves(labels)


# ------------------------------------------------------------------------------------------------- PR
def remove_functions(path: str, source: str, names: set[str]) -> str:
    """Fonksiyonları ve hemen üstlerindeki boş satırları siler."""
    lines, drop = source.split("\n"), set()
    for c in chunk_source(path, source):
        if c.kind in ("function", "method") and c.name in names:
            start = c.start_line - 1
            while start > 0 and not lines[start - 1].strip():
                start -= 1
            drop.update(range(start, c.end_line))
    return "\n".join(ln for i, ln in enumerate(lines) if i not in drop)


def build_pr(files: dict[str, str], head: dict[str, str], functions: dict[str, set[str]]):
    """(base dosyaları, değişen dosyaların head hali, diff). functions: {yol: eklenecek fonksiyon adları}"""
    base, changed, diffs = dict(files), {}, []
    for path, names in sorted(functions.items()):
        base[path] = remove_functions(path, head[path], names)
        changed[path] = head[path]
        diffs.append(make_diff(path, base[path].split("\n"), head[path].split("\n")))
    return base, changed, "".join(diffs)


def convert(rec: dict, files: dict[str, str]) -> dict:
    """Bir kaydı hatalı PR'a ve (mümkünse) düzeltilmiş ikizine çevirir. Uygun değilse Skip."""
    buggy, clean, labels = {}, {}, []
    for path, part in split_patch(rec["patch"]).items():
        if not path.endswith(".py") or TEST_PATH.search(path):
            continue
        if re.search(r"^(new|deleted) file mode", part, re.M):
            raise Skip("yama dosya ekliyor ya da siliyor")
        if path not in files:
            raise Skip("değişen dosya indeks dışında")
        original = files[path]
        patched = apply_patch(original, part)
        # SWE-smith yaması hatayı ekler, SWE-rebench yaması hatayı düzeltir
        clean[path], buggy[path] = (original, patched) if rec["source"] == "smith" else (patched, original)
        labels += find_labels(path, buggy[path], clean[path])
    if not labels:
        raise Skip("fonksiyon içinde kod değişikliği yok")
    if len(labels) > MAX_LABELS:
        raise Skip("dağınık değişiklik (3'ten fazla yer)")
    functions: dict[str, set[str]] = {}
    for lb in labels:
        functions.setdefault(lb.file, set()).add(lb.function)
    if sum(map(len, functions.values())) > MAX_FUNCTIONS:
        raise Skip("3'ten fazla fonksiyon")
    for path, names in functions.items():
        for c in chunk_source(path, buggy[path]):
            if c.name in names and c.kind != "class" and c.end_line - c.start_line + 1 > MAX_FUNCTION_LINES:
                raise Skip("fonksiyon çok uzun")

    base, head, diff = build_pr({**files, **buggy}, buggy, functions)
    added = added_lines(diff)
    if any(lb.line not in added.get(lb.file, set()) for lb in labels):
        raise Skip("etiket eklenen satırlarda değil")
    if any(ln.startswith("-") and not ln.startswith("---") for ln in diff.splitlines()):
        raise Skip("diff satır siliyor")
    out = {"labels": labels, "bug": (base, head, diff), "clean": None}
    clean_names = {p: {c.name for c in chunk_source(p, clean[p])} for p in functions}
    if all(names <= clean_names[p] for p, names in functions.items()):
        out["clean"] = build_pr({**files, **clean}, clean, functions)
    return out


# --------------------------------------------------------------------------------------------- bağlam
class CachedEmbedder(OllamaEmbedder):
    """Vektörleri sqlite'ta saklar: aynı metin ikinci kez hesaplanmaz, yarıda kalan iş devam eder."""

    def __init__(self, path: Path, base_url: str, model: str):
        super().__init__(base_url, model)
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS v (k TEXT PRIMARY KEY, e BLOB)")
        self.computed = 0

    def _embed(self, texts: list[str]) -> list[list[float]]:
        keys = [hashlib.sha1(f"{self.model}\0{t[:MAX_CHARS]}".encode()).hexdigest() for t in texts]
        have: dict[str, list[float]] = {}
        for k in set(keys):
            row = self.db.execute("SELECT e FROM v WHERE k = ?", (k,)).fetchone()
            if row:
                have[k] = list(array("f", row[0]))
        todo = list({k: t for k, t in zip(keys, texts) if k not in have}.items())
        for i in range(0, len(todo), 32):
            batch = todo[i : i + 32]
            for (k, _), vec in zip(batch, super()._embed([t for _, t in batch])):
                have[k] = vec
                self.db.execute("INSERT OR REPLACE INTO v VALUES (?, ?)", (k, array("f", vec).tobytes()))
            self.db.commit()
            self.computed += len(batch)
        return [have[k] for k in keys]


def names_in_fix(labels: list[Label]) -> set[str]:
    """Hatalı ve düzeltilmiş satırlarda çağrılan isimler: hatayı anlamak için gerekebilecek tanımlar."""
    text = "\n".join(ln for lb in labels for ln in lb.buggy + lb.clean)
    return {n for n in re.findall(r"\b([A-Za-z_]\w*)\s*\(", text) if n not in _COMMON}


def get_context(repo: str, pr, embedder, budget: int):
    base, head, diff = pr
    store = MemoryStore()
    index_files(store, embedder, repo, "base", base)
    return store, retrieve(diff, head, store, embedder, repo, "base", budget)


def load_files(repo: str, commit: str) -> dict[str, str]:
    data = (RAW / "repos" / f"{repo.replace('/', '__')}.{commit[:8]}.tar.gz").read_bytes()
    return {p: t.replace("\r\n", "\n") for p, t in python_files_from_tarball(data).items()}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", default=str(RAW / "pilot_sample.jsonl"))
    ap.add_argument("--out", default=str(RAW / "pilot_examples.jsonl"))
    ap.add_argument("--count", action="store_true", help="bağlam getirme; sadece dönüştür ve parçaları say")
    ap.add_argument("--budget", type=int, default=2000)
    args = ap.parse_args()

    from app import config
    recs = [json.loads(x) for x in open(args.sample, encoding="utf-8")]
    skips, kept, chunks = Counter(), [], {}
    for rec in recs:
        files = load_files(rec["repo"], rec["commit"])
        chunks[(rec["repo"], rec["commit"])] = sum(len(chunk_source(p, s)) for p, s in files.items()) if args.count else 0
        try:
            kept.append((rec, convert(rec, files)))
        except Skip as x:
            skips[f"{rec['source']}: {x}"] += 1
    by = Counter(r["source"] for r, _ in kept)
    print(f"dönüştürülen {len(kept)}/{len(recs)} {dict(by)}, düzeltilmiş ikizi olan {sum(bool(c['clean']) for _, c in kept)}")
    for reason, n in skips.most_common():
        print(f"  {n:3}  atıldı: {reason}")
    print("etiket türü:", dict(Counter(lb.kind for _, c in kept for lb in c["labels"])),
          "| kayıt başına etiket:", dict(Counter(len(c["labels"]) for _, c in kept)))
    if args.count:
        print(f"toplam parça {sum(chunks.values())}, en büyük: {sorted(((n, k[0]) for k, n in chunks.items()), reverse=True)[:5]}")
        return

    embedder = CachedEmbedder(RAW / "embed_cache.sqlite", config.OLLAMA_BASE_URL, config.EMBED_MODEL)
    started = time.perf_counter()
    with open(args.out, "w", encoding="utf-8") as f:
        for i, (rec, conv) in enumerate(kept, 1):
            t, before = time.perf_counter(), embedder.computed
            store, ctx = get_context(rec["repo"], conv["bug"], embedder, args.budget)
            own = {lb.function.rsplit(".", 1)[-1] for lb in conv["labels"]}
            needed = {n for n in names_in_fix(conv["labels"]) - own if store.by_name(rec["repo"], "base", n)}
            got = {it.chunk.short_name for it in ctx.items}
            row = {**{k: rec[k] for k in ("source", "repo", "commit", "instance_id", "problem_statement", "license")},
                   "labels": [asdict(lb) for lb in conv["labels"]], "diff": conv["bug"][2],
                   "prompt": build_review_prompt(conv["bug"][2], ctx.render()),
                   "context": [{"file": it.chunk.file, "name": it.chunk.name, "reason": it.reason} for it in ctx.items],
                   "fix_names": sorted(needed), "fix_names_retrieved": sorted(needed & got), "clean_prompt": None}
            if conv["clean"]:
                _, cctx = get_context(rec["repo"], conv["clean"], embedder, args.budget)
                row["clean_diff"] = conv["clean"][2]
                row["clean_prompt"] = build_review_prompt(conv["clean"][2], cctx.render())
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{i}/{len(kept)} {rec['repo']}: {embedder.computed - before} yeni embedding, {time.perf_counter() - t:.0f} sn, "
                  f"{len(ctx.items)} bağlam, prompt {len(row['prompt'])} krk, düzeltmedeki isimler {len(needed & got)}/{len(needed)}",
                  flush=True)
    print(f"bitti: {(time.perf_counter() - started) / 60:.1f} dk, {embedder.computed} embedding -> {args.out}")


if __name__ == "__main__":
    main()
