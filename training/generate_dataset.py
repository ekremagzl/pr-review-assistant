"""İnce ayar için eğitim verisi üretir.

Her örnek, botun modele gönderdiğinin AYNISI olan bir sohbettir:
  system    -> app.review.SYSTEM_PROMPT
  user      -> app.review.build_review_prompt(diff)   (satır numaralı diff)
  assistant -> doğru cevap: ReviewResult JSON'u

Diff'ler şöyle kurulur:
- bug_templates.py'deki şablonlardan 1-9 fonksiyon (hatalı ya da doğru hali; v3'te üst sınır 3'ten 9'a çıktı)
- Python standart kütüphanesinden ve kurulu paketlerden alınmış gerçek, temiz fonksiyonlar
- %70 "yeni dosya" diff'i, %30 "mevcut dosyaya ekleme" diff'i (bağlam satırlarıyla)
- Örneklerin yaklaşık %30'u tamamen hatasız (doğru cevap: boş bulgu listesi)

Doğru cevaptaki satır numaraları, hatanın yeni dosyadaki gerçek satırıdır; model tahmin etmez,
annotate_diff ile her satırın numarasını görür.

Kullanım:
    python training/generate_dataset.py --n 3000 --out training/data
"""

import argparse
import ast
import json
import random
import re
import sys
import sysconfig
from collections import Counter
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.review import CATEGORY_LABELS, SYSTEM_PROMPT, Category, ReviewResult, build_review_prompt  # noqa: E402
from bug_templates import BUG_MARK, NOUNS, SLOT_POOLS, TEMPLATES, VERBS, BugTemplate  # noqa: E402

# Gerçek fonksiyonlarda bu kalıplar varsa alınmaz: şablonlarımızın öğrettiği hatalara benziyorlar
# ama etiketlenmemiş olurlar, modele "bu hata değil" diye yanlış öğretirler.
RISKY = re.compile(
    r"eval\(|exec\(|pickle|shell=True|os\.system|==\s*None|!=\s*None|==\s*True|==\s*False|"
    r"except\s*:|except Exception:\s*\n\s*pass|yaml\.load|verify=False|md5|= open\(|"
    r"\+=\s*str\(|=\s*\[\]\s*[,)]|=\s*\{\}\s*[,)]|/\s*len\(|range\(len\([^)]*\)\s*\+\s*1|execute\(|"
    # v2 şablonlarının kalıpları
    r"\(open\(|\[len\(|mktemp\(|chmod\(|debug=True|allow_origins|\.pop\(0\)|time\.sleep\(|"
    r"readlines\(\)|while True:|datetime\.now\(\)|re\.match\(|finally:\s*\n(?:.*\n)?\s*return|"
    r"return True\s*\n\s*else:\s*\n\s*return False|^\s+(list|filter|sum|max|id|type|input) = |"
    r"hashlib\.(sha1|sha256|sha512)\(|connect\(|unsafe_load|Popen\(|\.format\(|[\"']\s*%\s*[\w(]|\+=\s*f[\"']",
    re.MULTILINE,
)

FILE_DIRS = ["app/services", "app/api", "src/core", "app/utils", "lib", "service", "app/repositories"]
REAL_SOURCES = ["stdlib", "httpx", "starlette", "anyio", "jwt", "pydantic"]


# ---------------------------------------------------------------------------- gerçek fonksiyonlar
def collect_real_functions(limit_per_source: int = 1500) -> list[str]:
    """Temiz gerçek fonksiyonlar: 4-25 satır, kısa satırlar, riskli kalıp içermeyen."""
    roots = []
    for name in REAL_SOURCES:
        if name == "stdlib":
            roots.append(Path(sysconfig.get_paths()["stdlib"]))
        else:
            try:
                mod = __import__(name)
                roots.append(Path(mod.__file__).parent)
            except ImportError:
                pass

    functions: list[str] = []
    for root in roots:
        found = 0
        for py in sorted(root.rglob("*.py")):
            if any(part in {"test", "tests", "idlelib", "turtledemo", "site-packages", "__pycache__"}
                   for part in py.relative_to(root).parts[:-1]) and root.name != "site-packages":
                continue
            try:
                source = py.read_text(encoding="utf-8")
                tree = ast.parse(source)
            except (UnicodeDecodeError, SyntaxError, ValueError):
                continue
            for node in tree.body:  # sadece modül seviyesindeki fonksiyonlar
                if not isinstance(node, ast.FunctionDef) or node.decorator_list:
                    continue
                seg = ast.get_source_segment(source, node)
                if not seg:
                    continue
                lines = seg.splitlines()
                if not 4 <= len(lines) <= 25 or any(len(ln) > 100 or "\t" in ln for ln in lines):
                    continue
                if RISKY.search(seg) or not seg.isascii():
                    continue
                functions.append(seg + "\n")
                found += 1
                if found >= limit_per_source:
                    break
            if found >= limit_per_source:
                break
    return functions


# ---------------------------------------------------------------------------- şablon doldurma
def fill(template: BugTemplate, buggy: bool, fn_name: str, rng: random.Random):
    """Şablonu rastgele adlarla doldurur. (kod_satırları, hatalı_satır_indeksi|None, açıklamalar) döndürür."""
    text = template.buggy if buggy else template.clean
    names = set(re.findall(r"\$(\w+)", text + template.explanation + template.suggestion + template.title))
    values: dict[str, str] = {"fn": fn_name}
    used = {fn_name}
    for name in sorted(names - {"fn"}):
        pool = template.slots.get(name) or SLOT_POOLS.get(name) or [name]
        choices = [v for v in pool if v not in used] or pool
        values[name] = rng.choice(choices)
        used.add(values[name])

    code = Template(text).safe_substitute(values)
    lines = code.rstrip("\n").splitlines()
    bug_index = None
    for i, line in enumerate(lines):
        if BUG_MARK in line:
            bug_index = i
            lines[i] = line.replace("  " + BUG_MARK, "").replace(BUG_MARK, "").rstrip()
    texts = {k: Template(getattr(template, k)).safe_substitute(values) for k in ("title", "explanation", "suggestion")}
    return lines, bug_index, texts


def random_fn_name(rng: random.Random, used: set[str]) -> str:
    while True:
        name = f"{rng.choice(VERBS)}_{rng.choice(NOUNS)}"
        if rng.random() < 0.3:
            name += rng.choice(["s", "_by_id", "_list", "_data", "_info"])
        if name not in used:
            used.add(name)
            return name


# ---------------------------------------------------------------------------- diff kurma
def fake_sha(rng: random.Random) -> str:
    return "".join(rng.choice("0123456789abcdef") for _ in range(7))


# Örnek başına şablon fonksiyonu sayısı.
# v1/v2'de 1-3'tü; doğru cevapta en fazla 3 bulgu oluyordu. Test PR'larında 3-8 hata var ve v2 her PR'a
# 1-2 bulgu yazıp duruyordu: model "bir PR'da en fazla 2-3 sorun olur" alışkanlığı edinmişti.
# v3: örneklerin yarısı 4-9 şablonlu (her şablon %80 ihtimalle hatalı -> 3-8 bulgu).
SIZE_CHOICES = [1, 1, 2, 2, 3, 3, 4, 5, 6, 7, 8, 9]
MAX_CHARS = 11000  # ~3400 token; notebook'taki MAX_SEQ_LENGTH=4096 sınırının altında kalsın (kesilmesin)


def build_example(rng: random.Random, real_functions: list[str]) -> dict:
    all_clean = rng.random() < 0.20
    n_templates = rng.choice(SIZE_CHOICES)
    used_names: set[str] = set()

    # Şablon fonksiyonları
    blocks: list[tuple[list[str], int | None, BugTemplate, dict]] = []
    imports: set[str] = set()
    for template in rng.sample(TEMPLATES, n_templates):
        buggy = (not all_clean) and rng.random() < 0.80
        lines, bug_idx, texts = fill(template, buggy, random_fn_name(rng, used_names), rng)
        blocks.append((lines, bug_idx if buggy else None, template, texts))
        imports.update(template.imports)

    path = f"{rng.choice(FILE_DIRS)}/{rng.choice(NOUNS)}_{rng.choice(['service', 'utils', 'handlers', 'store', 'client', 'jobs'])}.py"
    mode = "new" if rng.random() < 0.70 else "modify"

    # Eklenen (+) bölüm: import'lar (yeni dosyada) + fonksiyonlar, aralarına gerçek fonksiyonlar karışır
    added: list[str] = []
    bug_positions: list[tuple[int, BugTemplate, dict]] = []  # (added içindeki indeks, şablon, metinler)

    if mode == "new" and imports:
        added += sorted(imports) + ["", ""]

    pieces = [("tpl", b) for b in blocks]
    if mode == "new":
        # Büyük örneklerde daha az gerçek fonksiyon: uzunluk sınırı aşılmasın
        for _ in range(rng.choice([0, 1, 1, 2] if n_templates <= 4 else [0, 1])):
            pieces.append(("real", rng.choice(real_functions).rstrip("\n").splitlines()))
    rng.shuffle(pieces)

    for kind, piece in pieces:
        if kind == "tpl":
            lines, bug_idx, template, texts = piece
            start = len(added)
            added += lines
            if bug_idx is not None:
                bug_positions.append((start + bug_idx, template, texts))
        else:
            added += piece
        added += ["", ""]
    while added and added[-1] == "":
        added.pop()

    if mode == "new":
        header = [
            f"diff --git a/{path} b/{path}",
            "new file mode 100644",
            f"index 0000000..{fake_sha(rng)}",
            "--- /dev/null",
            f"+++ b/{path}",
            f"@@ -0,0 +1,{len(added)} @@",
        ]
        body = ["+" + ln for ln in added]
        first_new_line = 1
    else:
        # Mevcut dosyanın ortasına ekleme: önce/sonra gerçek koddan bağlam satırları
        before = rng.choice(real_functions).rstrip("\n").splitlines()[-3:]
        after = rng.choice(real_functions).rstrip("\n").splitlines()[:3]
        start_line = rng.randint(12, 240)
        added = ["", ""] + added + ["", ""]
        old_len = len(before) + len(after)
        new_len = old_len + len(added)
        header = [
            f"diff --git a/{path} b/{path}",
            f"index {fake_sha(rng)}..{fake_sha(rng)} 100644",
            f"--- a/{path}",
            f"+++ b/{path}",
            f"@@ -{start_line},{old_len} +{start_line},{new_len} @@",
        ]
        body = [" " + ln for ln in before] + ["+" + ln for ln in added] + [" " + ln for ln in after]
        first_new_line = start_line + len(before)
        bug_positions = [(idx + 2, t, x) for idx, t, x in bug_positions]  # başa eklenen 2 boş satır

    diff = "\n".join(header + body) + "\n"

    findings = []
    for idx, template, texts in sorted(bug_positions, key=lambda p: p[0]):
        findings.append({
            "file": path,
            "line": first_new_line + idx,
            "category": template.category,
            "severity": template.severity,
            "title": texts["title"],
            "explanation": texts["explanation"],
            "suggestion": texts["suggestion"],
        })

    if findings:
        cats = sorted({CATEGORY_LABELS[Category(f["category"])] for f in findings})
        summary = f"Bu PR'da {len(findings)} sorun bulundu ({', '.join(cats).lower()})."
    else:
        summary = "Değişikliklerde bir sorun bulunmadı."

    answer = ReviewResult.model_validate({"summary": summary, "findings": findings})  # şemaya uygunluk kontrolü
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_review_prompt(diff)},
            {"role": "assistant", "content": answer.model_dump_json()},
        ],
        "meta": {
            "mode": mode,
            "path": path,
            "templates": [b[2].key + ("*" if b[1] is not None else "") for b in blocks],
            "bugs": [f["line"] for f in findings],
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=3000, help="toplam örnek sayısı")
    parser.add_argument("--val", type=float, default=0.05, help="doğrulama oranı")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default=str(ROOT / "training" / "data"))
    args = parser.parse_args()

    rng = random.Random(args.seed)
    real = collect_real_functions()
    print(f"Gerçek temiz fonksiyon: {len(real)}")

    examples, too_long = [], 0
    while len(examples) < args.n:
        ex = build_example(rng, real)
        if sum(len(m["content"]) for m in ex["messages"]) > MAX_CHARS:
            too_long += 1  # çok uzun: atla, yenisini üret
            continue
        examples.append(ex)
    print(f"Uzunluk sınırı yüzünden atlanan: {too_long}")
    n_val = max(1, int(len(examples) * args.val))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, part in (("train.jsonl", examples[n_val:]), ("val.jsonl", examples[:n_val])):
        with open(out / name, "w", encoding="utf-8") as f:
            for ex in part:
                f.write(json.dumps(ex, ensure_ascii=False) + "\n")

    # Özet istatistikler
    bug_counter = Counter(t.rstrip("*") for ex in examples for t in ex["meta"]["templates"] if t.endswith("*"))
    clean = sum(1 for ex in examples if not ex["meta"]["bugs"])
    chars = [sum(len(m["content"]) for m in ex["messages"]) for ex in examples]
    print(f"Örnek: {len(examples)} (eğitim {len(examples) - n_val}, doğrulama {n_val})")
    print(f"Hatasız örnek: {clean} (%{100 * clean / len(examples):.0f})")
    print(f"Mod: {Counter(ex['meta']['mode'] for ex in examples)}")
    print(f"Ortalama uzunluk: {sum(chars) / len(chars):.0f} karakter (~{sum(chars) / len(chars) / 3.2:.0f} token), en uzun {max(chars)}")
    print("Hata türleri:", dict(sorted(bug_counter.items())))
    print("Örnek başına bulgu sayısı:", dict(sorted(Counter(len(ex["meta"]["bugs"]) for ex in examples).items())))


if __name__ == "__main__":
    main()
