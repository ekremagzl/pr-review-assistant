"""Bir modelin bulgularını test setindeki doğru cevaplarla karşılaştırır.

Eşleşme kuralı: bulgu, gerçek bir hatayla
  - aynı satırda ya da en fazla ±3 satır uzakta olmalı, VE
  - aynı kategoride olmalı (hata birden çok kategoriye uyuyorsa herhangi biri).
Sadece satır yakınlığına bakmak, aynı bölgedeki ilgisiz bir yorumu da "buldu" sayar; bu yüzden
kategori de şart. Her hata en fazla bir bulguyla eşleşir (aynı hatayı iki kez yazmak 1 doğru + 1 yanlış alarm).

Sayımlar:
  TP (doğru bulgu)   gerçek bir hatayla eşleşen bulgu
  FP (yanlış alarm)  hiçbir hatayla eşleşmeyen bulgu (tartışmalı MAYBE satırlarına denk gelenler sayılmaz)
  FN (kaçırılan)     hiçbir bulguyla eşleşmeyen hata
  precision = TP / (TP + FP)   "yazdığı bulguların ne kadarı doğru"
  recall    = TP / (TP + FN)   "gerçek hataların ne kadarını buldu"
  F1        = ikisinin harmonik ortalaması

Kullanım:
    python eval/score.py eval/results/A_gemini.json eval/results/B_base_7b.json ...
    python eval/score.py --validate ...   # her modelin yanına doğrulama katmanından geçmiş hali de eklenir
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTSET = ROOT / "eval" / "testset.json"
LINE_TOLERANCE = 3
CATEGORIES = ["security", "bug_risk", "performance", "readability"]


def load_testset() -> dict[str, dict]:
    return {c["id"]: c for c in json.loads(TESTSET.read_text(encoding="utf-8"))["cases"]}


def _near(finding: dict, label: dict, check_category: bool = True) -> bool:
    close = abs(finding["line"] - label["line"]) <= LINE_TOLERANCE
    return close and (not check_category or finding["category"] in label["categories"])


def match_case(case: dict, findings: list[dict]) -> dict:
    """Tek bir PR için bulguları hatalarla eşleştirir (en yakın satırlar önce)."""
    bugs = case["bugs"]
    pairs = sorted(
        (abs(f["line"] - b["line"]), fi, bi)
        for fi, f in enumerate(findings)
        for bi, b in enumerate(bugs)
        if _near(f, b)
    )
    matched_f, matched_b = {}, set()
    for _, fi, bi in pairs:
        if fi not in matched_f and bi not in matched_b:
            matched_f[fi] = bi
            matched_b.add(bi)

    fp, ignored, wrong_category = [], [], []
    for fi, f in enumerate(findings):
        if fi in matched_f:
            continue
        if any(_near(f, m) for m in case["maybe"]):
            ignored.append(f)
        else:
            fp.append(f)
            if any(_near(f, b, check_category=False) for b in bugs):
                wrong_category.append(f)  # yeri doğru ama kategori yanlış (bilgi amaçlı)

    return {
        "tp": len(matched_f),
        "fp": len(fp),
        "fn": len(bugs) - len(matched_b),
        "found": [bugs[bi] for bi in sorted(matched_b)],
        "missed": [b for bi, b in enumerate(bugs) if bi not in matched_b],
        "false_alarms": fp,
        "wrong_category": len(wrong_category),
        "ignored": len(ignored),
    }


def _ratio(a: int, b: int) -> float:
    return a / b if b else 0.0


def score_run(run: dict, testset: dict[str, dict]) -> dict:
    """Bir çalıştırmanın (tek model, tüm PR'lar) toplam metrikleri."""
    tp = fp = fn = wrong_cat = 0
    seen = {"tp": 0, "all": 0}
    ood = {"tp": 0, "all": 0}
    by_cat = {c: {"tp": 0, "all": 0} for c in CATEGORIES}
    clean_fp, per_case = 0, {}
    seconds, errors, out_tokens = [], 0, []

    for case_id, case in testset.items():
        r = run["results"].get(case_id)
        if r is None:
            continue
        m = match_case(case, r["findings"])
        per_case[case_id] = m
        tp, fp, fn, wrong_cat = tp + m["tp"], fp + m["fp"], fn + m["fn"], wrong_cat + m["wrong_category"]
        if not case["bugs"]:
            clean_fp += m["fp"]
        found_ids = {id(b) for b in m["found"]}
        for b in case["bugs"]:
            bucket = ood if b["ood"] else seen
            bucket["all"] += 1
            by_cat[b["categories"][0]]["all"] += 1
            if id(b) in found_ids:
                bucket["tp"] += 1
                by_cat[b["categories"][0]]["tp"] += 1
        seconds.append(r["seconds"])
        errors += bool(r.get("error"))
        if r.get("stats", {}).get("output_tokens"):
            out_tokens.append(r["stats"]["output_tokens"])

    precision, recall = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
    return {
        "name": run["name"],
        "model": run["model"],
        "cases": len(per_case),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": _ratio(2 * precision * recall, precision + recall),
        "recall_seen": _ratio(seen["tp"], seen["all"]),
        "recall_ood": _ratio(ood["tp"], ood["all"]),
        "recall_by_category": {c: _ratio(v["tp"], v["all"]) for c, v in by_cat.items() if v["all"]},
        "clean_fp": clean_fp,
        "wrong_category": wrong_cat,
        "errors": errors,
        "avg_seconds": _ratio(sum(seconds), len(seconds)),
        "total_seconds": sum(seconds),
        "avg_output_tokens": _ratio(sum(out_tokens), len(out_tokens)) if out_tokens else None,
        "per_case": per_case,
    }


def report(scores: list[dict]) -> str:
    pct = lambda x: f"%{100 * x:.0f}"  # noqa: E731
    lines = [
        "## Genel sonuç",
        "",
        "| Model | Doğru (TP) | Yanlış alarm (FP) | Kaçırılan (FN) | Precision | Recall | F1 | "
        "Recall (eğitimde görülen tür) | Recall (görülmeyen tür) | Hatasız PR'larda yanlış alarm | "
        "Hatalı JSON / hata | Ort. süre |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in scores:
        lines.append(
            f"| {s['name']} | {s['tp']} | {s['fp']} | {s['fn']} | {pct(s['precision'])} | {pct(s['recall'])} | "
            f"{pct(s['f1'])} | {pct(s['recall_seen'])} | {pct(s['recall_ood'])} | {s['clean_fp']} | "
            f"{s['errors']} | {s['avg_seconds']:.1f} sn |"
        )

    lines += ["", "## Kategoriye göre recall", "", "| Model | " + " | ".join(CATEGORIES) + " |",
              "|---|" + "---|" * len(CATEGORIES)]
    for s in scores:
        cells = [pct(s["recall_by_category"][c]) if c in s["recall_by_category"] else "-" for c in CATEGORIES]
        lines.append(f"| {s['name']} | " + " | ".join(cells) + " |")

    lines += ["", "## PR bazında (TP / FP / FN)", "", "| PR | " + " | ".join(s["name"] for s in scores) + " |",
              "|---|" + "---|" * len(scores)]
    case_ids = sorted({cid for s in scores for cid in s["per_case"]})
    for cid in case_ids:
        cells = []
        for s in scores:
            m = s["per_case"].get(cid)
            cells.append(f"{m['tp']} / {m['fp']} / {m['fn']}" if m else "-")
        lines.append(f"| {cid} | " + " | ".join(cells) + " |")

    lines += ["", f"Eşleşme kuralı: satır ±{LINE_TOLERANCE} ve aynı kategori. "
              "Modeller: " + "; ".join(f"{s['name']} = `{s['model']}`" for s in scores)]
    return "\n".join(lines)


def validated_run(run: dict, testset: dict[str, dict]) -> dict:
    """Bir çalıştırmanın bulgularını botun doğrulama katmanından (app/validate.py) geçirir.

    Modeller yeniden çalıştırılmaz: kayıtlı bulgulara botun yaptığı elemenin aynısı uygulanır.
    """
    sys.path.insert(0, str(ROOT))
    from app.review import Finding, ReviewResult
    from app.validate import validate_result

    results = {}
    for case_id, r in run["results"].items():
        raw = ReviewResult(summary="", findings=[Finding.model_validate(f) for f in r["findings"]])
        kept, rejected = validate_result(raw, testset[case_id]["diff"])
        results[case_id] = {**r, "findings": [f.model_dump(mode="json") for f in kept.findings],
                            "rejected": len(rejected)}
    return {**run, "name": run["name"] + " + doğrulama", "results": results}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    validate = "--validate" in args
    paths = [Path(p) for p in args if p != "--validate"] or sorted((ROOT / "eval" / "results").glob("*.json"))
    if not paths:
        sys.exit("Sonuç dosyası yok. Önce eval/run_eval.py çalıştırın.")
    testset = load_testset()
    runs = []
    for p in paths:
        run = json.loads(p.read_text(encoding="utf-8"))
        runs.append(run)
        if validate:
            runs.append(validated_run(run, testset))
    scores = [score_run(run, testset) for run in runs]
    text = report(scores)
    print(text)
    out = ROOT / "eval" / "results" / "report.md"
    out.write_text("# Değerlendirme sonuçları\n\n" + text + "\n", encoding="utf-8")
    print(f"\n-> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
