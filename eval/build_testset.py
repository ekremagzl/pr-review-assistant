"""Test setini eval/cases/ altındaki kaynak dosyalardan üretir.

Her test PR'ı bir klasördür:
  before.py  (isteğe bağlı) PR'dan önceki dosya. Yoksa PR yeni dosya ekliyor demektir.
  after.py   PR'dan sonraki dosya. Hatalı satırların sonunda işaret var:
               # BUG(security)                 -> eğitimde görülen türde hata
               # BUG(security, ood)            -> eğitimde HİÇ görülmeyen türde hata (out-of-distribution)
               # BUG(bug_risk|performance)     -> iki kategori de doğru sayılır
               # MAYBE(readability)            -> tartışmalı: bulunursa doğru, bulunmazsa kaçırma sayılmaz
manifest.json  her PR'ın dosya yolu ve açıklaması.

Script işaretleri siler, before/after farkından gerçek bir git diff'i üretir ve
işaretli satırların diff'te eklenen (+) satırlar olduğunu kontrol eder.
Model işaretleri hiçbir zaman görmez.

Çıktı: eval/testset.json (tüm PR'lar + doğru cevaplar) ve her klasörde okunabilir pr.diff

Kullanım:
    python eval/build_testset.py
    python eval/build_testset.py --cases eval/cases_v2 --out eval/testset_v2.json   (yeni set, Bölüm 1)
"""

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.review import Category  # noqa: E402

CASES_DIR = ROOT / "eval" / "cases"
OUT = ROOT / "eval" / "testset.json"
MARK = re.compile(r"\s*#\s*(BUG|MAYBE)\(([^)]*)\)\s*$")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
VALID = {c.value for c in Category}


def parse_labels(text: str):
    """İşaretleri ayıklar: (temiz satırlar, etiketler)."""
    lines, labels = [], []
    for number, line in enumerate(text.splitlines(), start=1):
        mark = MARK.search(line)
        if mark:
            kind, inner = mark.groups()
            parts = [p.strip() for p in inner.split(",")]
            categories = parts[0].split("|")
            unknown = set(categories) - VALID
            if unknown:
                raise ValueError(f"satır {number}: bilinmeyen kategori {unknown}")
            labels.append({"line": number, "kind": kind, "categories": categories, "ood": "ood" in parts[1:],
                           # ctx: hata ancak başka dosyaya/fonksiyona bakınca anlaşılıyor (RAG ölçümü, eval/rag_cases)
                           "needs_context": "ctx" in parts[1:]})
            line = line[: mark.start()]
        lines.append(line)
    return lines, labels


def short_sha(lines: list[str]) -> str:
    return hashlib.sha1("\n".join(lines).encode()).hexdigest()[:7]


def make_diff(path: str, before: list[str] | None, after: list[str]) -> str:
    if before is None:  # yeni dosya, GitHub'ın ürettiği biçimde
        header = [
            f"diff --git a/{path} b/{path}",
            "new file mode 100644",
            f"index 0000000..{short_sha(after)}",
            "--- /dev/null",
            f"+++ b/{path}",
            f"@@ -0,0 +1,{len(after)} @@",
        ]
        return "\n".join(header + ["+" + ln for ln in after]) + "\n"
    body = list(difflib.unified_diff(before, after, f"a/{path}", f"b/{path}", lineterm="", n=3))
    header = [f"diff --git a/{path} b/{path}", f"index {short_sha(before)}..{short_sha(after)} 100644"]
    return "\n".join(header + body) + "\n"


def added_line_numbers(diff: str) -> set[int]:
    """Diff'te eklenen (+) satırların yeni dosyadaki numaraları."""
    added, new_line = set(), None
    for line in diff.splitlines():
        hunk = HUNK.match(line)
        if hunk:
            new_line = int(hunk.group(1))
        elif new_line is None or line.startswith(("\\", "-")):
            continue
        else:
            if line.startswith("+"):
                added.add(new_line)
            new_line += 1
    return added


def main():
    global CASES_DIR, OUT
    p = argparse.ArgumentParser()
    p.add_argument("--cases", type=Path, default=CASES_DIR)
    p.add_argument("--out", type=Path, default=OUT)
    args = p.parse_args()
    CASES_DIR, OUT = args.cases.resolve(), args.out.resolve()
    manifest = json.loads((CASES_DIR / "manifest.json").read_text(encoding="utf-8"))
    cases = []
    for case_id, info in manifest.items():
        folder = CASES_DIR / case_id
        after, labels = parse_labels((folder / "after.py").read_text(encoding="utf-8"))
        before_file = folder / "before.py"
        before = before_file.read_text(encoding="utf-8").splitlines() if before_file.exists() else None

        diff = make_diff(info["path"], before, after)
        added = added_line_numbers(diff)
        for label in labels:
            if label["line"] not in added:
                raise ValueError(f"{case_id}: satır {label['line']} işaretli ama diff'te eklenen satır değil")
        (folder / "pr.diff").write_text(diff, encoding="utf-8", newline="\n")

        cases.append({
            "id": case_id,
            "path": info["path"],
            "description": info["description"],
            **{k: info[k] for k in ("repo", "commit", "license") if k in info},
            "mode": "new" if before is None else "modify",
            "diff": diff,
            "bugs": [{k: v for k, v in lb.items() if k != "kind"} for lb in labels if lb["kind"] == "BUG"],
            "maybe": [{k: v for k, v in lb.items() if k != "kind"} for lb in labels if lb["kind"] == "MAYBE"],
        })

    OUT.write_text(json.dumps({"cases": cases}, ensure_ascii=False, indent=1), encoding="utf-8")

    bugs = [b for c in cases for b in c["bugs"]]
    print(f"{len(cases)} PR, {len(bugs)} hata "
          f"(eğitimde görülen tür: {sum(not b['ood'] for b in bugs)}, görülmeyen: {sum(b['ood'] for b in bugs)}), "
          f"tartışmalı: {sum(len(c['maybe']) for c in cases)}")
    for c in cases:
        print(f"  {c['id']:<28} {c['mode']:<7} {len(c['diff'].splitlines()):>3} diff satırı, "
              f"hata satırları {[b['line'] for b in c['bugs']]}")
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
