"""Bölüm 3: sample.jsonl'daki gerçek hata kayıtlarını botun göreceği PR'lara çevirir (training/real_data.py'nin convert'i,
v5-veri-plani.md §4). base = hatalı fonksiyonun olmadığı depo, head = fonksiyonun hatalı haliyle eklendiği depo.
Bağlam (RAG) burada getirilmez; Kaggle'da botun koduyla üretilir. Depo kodu yalnızca metin olarak okunur.

Çıktı: her kayıt için <no>_<kısa ad>/pr.diff ve testset_real.json (build_testset.py biçimi + gerçek kayıt bilgileri).
Kategori ve not elle yazılır (CASES), model çalıştırılmadan; sonuç görüldükten sonra değiştirilmez.

Kullanım: .venv/Scripts/python.exe eval/real_cases/convert_cases.py [--dry]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(ROOT / "training"), str(ROOT)]
sys.stdout.reconfigure(encoding="utf-8")

from real_data import Skip, convert, load_files  # noqa: E402

# labels.json: instance_id -> {name, labels: {"dosya:satır": {categories, ctx, note} | {maybe: neden}}} ya da {name, skip: neden}.
# Satırlar --dry çıktısından alınır.
CASES = json.loads((HERE / "labels.json").read_text(encoding="utf-8")) if (HERE / "labels.json").exists() else {}


def main():
    dry = "--dry" in sys.argv
    recs = [json.loads(x) for x in open(HERE / "sample.jsonl", encoding="utf-8")]
    out, n = [], 0
    for rec in recs:
        try:
            conv = convert(rec, load_files(rec["repo"], rec["commit"]))
        except Skip as x:
            print(f"ATILDI {rec['instance_id']}: {x}")
            continue
        labels = conv["labels"]
        if dry:
            print(f"=== {rec['instance_id']}  ({len(labels)} etiket, clean ikizi {'var' if conv['clean'] else 'yok'})")
            for lb in labels:
                print(f"  {lb.file}:{lb.line} [{lb.kind}] {lb.function}")
                for b in lb.buggy:
                    print(f"     hatalı: {b.strip()[:110]}")
                for c in lb.clean:
                    print(f"     doğru : {c.strip()[:110]}")
            continue
        info = CASES.get(rec["instance_id"])
        if info is None:
            raise SystemExit(f"labels.json'da yok: {rec['instance_id']}")
        if "skip" in info:
            print(f"ATILDI {rec['instance_id']}: {info['skip']}")
            continue
        if set(info["labels"]) != {f"{lb.file}:{lb.line}" for lb in labels}:
            raise SystemExit(f"etiketler uyuşmuyor: {rec['instance_id']}")
        name = info["name"]
        n += 1
        folder = HERE / f"{n:02d}_{name}"
        folder.mkdir(exist_ok=True)
        diff = conv["bug"][2]
        (folder / "pr.diff").write_text(diff, encoding="utf-8", newline="\n")
        bugs, maybe = [], []
        for lb in labels:
            x = info["labels"][f"{lb.file}:{lb.line}"]
            if "maybe" in x:
                # score.py tartışmalı satırı her kategoride nötr sayar
                maybe.append({"file": lb.file, "line": lb.line, "note": x["maybe"],
                              "categories": ["security", "bug_risk", "performance", "readability"]})
                continue
            bugs.append({"file": lb.file, "line": lb.line, "categories": x["categories"], "ood": False,
                         "needs_context": x["ctx"], "kind": lb.kind, "function": lb.function, "note": x["note"],
                         "buggy": lb.buggy, "clean": lb.clean})
        out.append({"case": folder.name, "diff": diff, "bugs": bugs, "maybe": maybe, "repo": rec["repo"],
                    "commit": rec["commit"], "license": rec["license"], "instance_id": rec["instance_id"],
                    "source": rec["source"]})
    if not dry:
        (HERE / "testset_real.json").write_text(json.dumps({"cases": out}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(out)} PR, {sum(len(c['bugs']) for c in out)} hata -> testset_real.json")


if __name__ == "__main__":
    main()
