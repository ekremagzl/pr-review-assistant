"""Test setindeki her PR'ı bir modele inceletir, bulguları ve süreleri kaydeder.

Bot ile AYNI kodu kullanır (app.review.review_diff); yani ölçülen şey, GitHub'da çalışan
botun gerçek davranışıdır.

Kullanım (proje klasöründen):
    python eval/run_eval.py --provider gemini --name A_gemini
    python eval/run_eval.py --provider ollama --model qwen2.5-coder:7b --name B_base_7b
    python eval/run_eval.py --provider ollama --model pr-reviewer-7b  --name C_finetuned_7b

Sonuç her PR'dan sonra eval/results/<name>.json dosyasına yazılır. Yarıda kesilirse aynı komut
tekrar çalıştırıldığında biten PR'ları atlar ve kaldığı yerden devam eder (--fresh ile baştan başlar).
"""

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True, choices=["gemini", "ollama"])
    parser.add_argument("--model", default="", help="boşsa sağlayıcının varsayılan modeli")
    parser.add_argument("--name", required=True, help="sonuç dosyasının adı, örn. B_base_7b")
    parser.add_argument("--cases", default="", help="sadece bu PR'lar, virgülle: 01,05")
    parser.add_argument("--pause", type=float, default=0, help="istekler arası bekleme (sn), API limitleri için")
    parser.add_argument("--fresh", action="store_true", help="önceki sonuçları silip baştan başla")
    return parser.parse_args()


async def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()

    # Ayarlar app.config import edilmeden önce verilmeli; .env'deki değerleri ezmez, onlardan önce gelir.
    os.environ["LLM_PROVIDER"] = args.provider
    if args.model:
        os.environ["LLM_MODEL"] = args.model
    else:
        os.environ.pop("LLM_MODEL", None)

    from app.llm import get_llm_client
    from app.review import review_diff
    from score import load_testset, score_run

    testset = load_testset()
    selected = [cid for cid in testset if not args.cases or cid.split("_")[0] in args.cases.split(",")]

    out = ROOT / "eval" / "results" / f"{args.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    run = {"name": args.name, "provider": args.provider, "model": "", "results": {}}
    if out.exists() and not args.fresh:
        run = json.loads(out.read_text(encoding="utf-8"))

    llm = get_llm_client()
    run["model"] = run["model"] or llm.name
    print(f"Model: {llm.name} | {len(selected)} PR -> {out.relative_to(ROOT)}")

    for i, case_id in enumerate(selected, start=1):
        if case_id in run["results"] and not run["results"][case_id].get("error"):
            print(f"[{i}/{len(selected)}] {case_id}: daha önce bitti, atlanıyor")
            continue
        start = time.perf_counter()
        if hasattr(llm, "last_stats"):
            llm.last_stats = {}  # önceki PR'ın token sayıları bu PR'a yazılmasın
        error, findings = None, []
        try:
            result = await review_diff(testset[case_id]["diff"], llm)
            findings = [f.model_dump(mode="json") for f in result.findings]
        except Exception as exc:  # hatalı JSON, zaman aşımı vb. — o PR'da 0 bulgu sayılır ve kaydedilir
            error = f"{type(exc).__name__}: {exc}"[:500]
        seconds = time.perf_counter() - start

        run["results"][case_id] = {
            "seconds": round(seconds, 1),
            "findings": findings,
            "error": error,
            "model_used": getattr(llm, "last_model", None) or llm.name,
            "stats": dict(getattr(llm, "last_stats", {}) or {}),
        }
        out.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
        status = f"HATA {error[:80]}" if error else f"{len(findings)} bulgu, satırlar {[f['line'] for f in findings]}"
        print(f"[{i}/{len(selected)}] {case_id}: {seconds:.1f} sn, {status}", flush=True)
        if args.pause and i < len(selected):
            await asyncio.sleep(args.pause)

    s = score_run(run, testset)
    print(f"\nTP {s['tp']}  FP {s['fp']}  FN {s['fn']} | precision %{100 * s['precision']:.0f}  "
          f"recall %{100 * s['recall']:.0f}  F1 %{100 * s['f1']:.0f} | "
          f"recall görülen/görülmeyen %{100 * s['recall_seen']:.0f}/%{100 * s['recall_ood']:.0f} | "
          f"ort. {s['avg_seconds']:.1f} sn")


if __name__ == "__main__":
    asyncio.run(main())
