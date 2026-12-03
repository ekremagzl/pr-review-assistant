"""Hazır açık modelleri Kaggle'da ölçmek için iki adım. Seçim kuralı: docs/model-secimi.md

    python eval/kaggle_bench.py export
        -> eval/kaggle_bench.ipynb   (istemler notebook'un içinde; Kaggle'a yalnızca bu dosya yüklenir)
    python eval/kaggle_bench.py import kaggle_sonuc.json
        -> eval/results/K_*.json, eval/rag_cases/<vaka>/results/K_*.json ve .html; kural tablosu ekrana yazılır

İstemler botun kodundan (build_review_prompt) üretilir, RAG bağlamı önceki ölçümde kayıtlı olandır; bilgisayarda
model ya da embedding çalışmaz. Cevaplar burada bot gibi Pydantic ve doğrulama katmanından geçer.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "eval")]

from app.review import SYSTEM_PROMPT, ReviewResult, build_review_prompt  # noqa: E402
from app.validate import validate_result  # noqa: E402
from score import load_testset, score_run, validated_run  # noqa: E402

CASES = ["01_shop_admin", "02_hotel_booking"]
CONTEXT_SOURCE = "A_gemini.json"  # bağlamın alındığı kayıtlı sonuç
MODELS = ["qwen2.5-coder:7b", "gpt-oss:20b", "mistral-small3.2:24b", "qwen3-coder:30b"]
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 4096}


def saved_case(case: str) -> dict:
    return json.loads((ROOT / "eval/rag_cases" / case / "results" / CONTEXT_SOURCE).read_text(encoding="utf-8"))


def case_diff(case: str) -> str:
    return (ROOT / "eval/rag_cases" / case / "pr.diff").read_text(encoding="utf-8")


def build_items() -> list[dict]:
    items = [{"id": f"ip2/{cid}", "prompt": build_review_prompt(c["diff"])} for cid, c in load_testset().items()]
    for case in CASES:
        diff, ctx = case_diff(case), saved_case(case)["context"]["rendered"]
        items.append({"id": f"rag/{case}/norag", "prompt": build_review_prompt(diff)})
        items.append({"id": f"rag/{case}/rag", "prompt": build_review_prompt(diff, ctx)})
    return items


# ---------------------------------------------------------------------------------------------- notebook
INTRO = """# Açık model karşılaştırması (PR İnceleme Asistanı)

**Ayarlar:** Accelerator = **GPU T4 x2**, Internet = **On**. Veri yüklemek gerekmez, istemler notebook'un içinde.
**Çalıştırma:** Save Version → Save & Run All. Bitince **Output** bölümünden `kaggle_sonuc.json` dosyasını indirin.
Her model sırayla iner, ölçülür ve silinir. Bir model hata verirse kaydedilir ve sıradakine geçilir."""

SETUP = """import subprocess, os, time, json, urllib.request, shutil
os.environ["OLLAMA_MODELS"] = "/tmp/ollama"       # /kaggle/working sınırlı, modeller oraya yazılmasın
print(subprocess.run("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; df -h /tmp | tail -1",
                     shell=True, capture_output=True, text=True).stdout)
subprocess.run("which zstd || (apt-get update -qq && apt-get install -y -qq zstd)", shell=True)
subprocess.run("curl -fsSL https://ollama.com/install.sh | sh", shell=True, check=True)
server = subprocess.Popen(["ollama", "serve"], stdout=open("/tmp/ollama.log", "w"), stderr=subprocess.STDOUT)

def api(path, body=None, timeout=900):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request("http://127.0.0.1:11434" + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

for _ in range(60):
    try:
        VERSION = api("/api/version")["version"]; break
    except OSError:
        time.sleep(1)
print("ollama", VERSION)"""

RUN = """OUT = "/kaggle/working/kaggle_sonuc.json"
res = json.load(open(OUT)) if os.path.exists(OUT) else {"ollama": VERSION, "options": B["options"], "models": {}}

def ask(model, prompt):
    body = {"model": model, "stream": False, "format": B["schema"], "options": B["options"], "keep_alive": "30m",
            "messages": [{"role": "system", "content": B["system"]}, {"role": "user", "content": prompt}]}
    if model.startswith("gpt-oss"):
        body["think"] = "low"
    d = api("/api/chat", body)
    return {"content": d["message"]["content"], "done_reason": d.get("done_reason"),
            "seconds": round((d["total_duration"] - d.get("load_duration", 0)) / 1e9, 1),
            "input_tokens": d.get("prompt_eval_count", 0), "output_tokens": d.get("eval_count", 0)}

for model in B["models"]:
    m = res["models"].setdefault(model, {"items": {}})
    todo = [it for it in B["items"] if "content" not in m["items"].get(it["id"], {})]
    if not todo:
        continue
    print("==", model, "iniyor", flush=True)
    p = subprocess.run(["ollama", "pull", model], capture_output=True, text=True)
    if p.returncode:
        m["error"] = p.stderr[-400:]; print("İNMEDİ", m["error"])
    else:
        m.pop("error", None)
        for it in todo:
            try:
                m["items"][it["id"]] = r = ask(model, it["prompt"])
                print(f'{it["id"]:32} {r["seconds"]:6} sn  {r["input_tokens"]}+{r["output_tokens"]} token  {r["done_reason"]}', flush=True)
            except Exception as e:
                m["items"][it["id"]] = {"error": f"{type(e).__name__}: {e}"[:400]}
                print(it["id"], "HATA", m["items"][it["id"]]["error"], flush=True)
            json.dump(res, open(OUT, "w"), ensure_ascii=False)
        try:  # modelin ne kadarı GPU'da: size_vram / size
            m["ps"] = [{k: x.get(k) for k in ("name", "size", "size_vram", "digest")} for x in api("/api/ps")["models"]]
            print(m["ps"])
        except Exception as e:
            print("ps okunamadı", e)
        subprocess.run(["ollama", "stop", model])
    subprocess.run(["ollama", "rm", model], capture_output=True)  # disk dolmasın (yalnızca Kaggle'daki kopya)
    json.dump(res, open(OUT, "w"), ensure_ascii=False)
print("bitti ->", OUT)"""


def export():
    bench = {"system": SYSTEM_PROMPT, "schema": ReviewResult.model_json_schema(), "options": OPTIONS,
             "models": MODELS, "items": build_items()}
    # Python metni olarak JSON: r''' içinde güvenli olması için bütün özel karakterler \u ile yazılır
    data = json.dumps(bench, ensure_ascii=True).replace("'", "\\u0027")
    cells = [("markdown", INTRO), ("code", SETUP), ("code", f"B = json.loads(r'''{data}''')\nprint(len(B['items']), 'istem')"),
             ("code", RUN)]
    nb = {"cells": [{"cell_type": t, "metadata": {}, "source": s.splitlines(keepends=True),
                     **({"execution_count": None, "outputs": []} if t == "code" else {})} for t, s in cells],
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
          "nbformat": 4, "nbformat_minor": 4}
    out = ROOT / "eval" / "kaggle_bench.ipynb"
    out.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    longest = max(len(it["prompt"]) for it in bench["items"])
    print(f"{len(bench['items'])} istem x {len(MODELS)} model, en uzun istem {longest} karakter -> {out.relative_to(ROOT)}")


# ------------------------------------------------------------------------------------------------ sonuç
def parse(item: dict | None) -> tuple[ReviewResult, str | None]:
    """Bottaki gibi: bozuk ya da yarım JSON, o PR'da 0 bulgu ve bir hata sayılır."""
    empty = ReviewResult(summary="", findings=[])
    if not item or "content" not in item:
        return empty, (item or {}).get("error", "sonuç yok")
    try:
        return ReviewResult.model_validate_json(item["content"]), None
    except ValueError as e:
        return empty, f"{item.get('done_reason')}: {e}"[:300]


def import_results(path: str):
    from compare_rag import render_html, score

    testset = load_testset()
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    print(f"Ollama {raw['ollama']}\n{'model':24} İP2 F1 (P/R, FP) | demo RAG'sız → RAG'lı: hata, bağlam, FP | hata sayısı | İP2 ort. sn")
    for model, m in raw["models"].items():
        if m.get("error") or not m["items"]:
            print(f"{model:24} ÇALIŞMADI: {m.get('error', 'sonuç yok')[:120]}")
            continue
        name = "K_" + model.replace(":", "_").replace("/", "_")
        errors, run = 0, {"name": name, "provider": "kaggle-ollama", "model": model, "results": {}}
        for cid in testset:
            it = m["items"].get(f"ip2/{cid}")
            result, err = parse(it)
            errors += bool(err)
            it = it or {}
            run["results"][cid] = {
                "seconds": it.get("seconds", 0), "findings": [f.model_dump(mode="json") for f in result.findings],
                "error": err, "model_used": model,
                "stats": {k: it.get(k, 0) for k in ("input_tokens", "output_tokens")}}
        (ROOT / "eval/results" / f"{name}.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
        s = score_run(validated_run(run, testset), testset)

        total = {mode: [0, 0, 0] for mode in ("norag", "rag")}
        for case in CASES:
            data, diff = saved_case(case), case_diff(case)
            ctx_bugs = {(b["file"], b["line"]) for b in data["bugs"] if b["needs_context"]}
            for mode in total:
                it = m["items"].get(f"rag/{case}/{mode}")
                result, err = parse(it)
                errors += bool(err)
                kept, rejected = validate_result(result, diff)
                findings = [f.model_dump(mode="json") for f in kept.findings]
                sc = score(data["bugs"], findings)
                data["modes"][mode] = {
                    "seconds": (it or {}).get("seconds", 0), "summary": kept.summary, "findings": findings, "error": err,
                    "rejected": [{"reason": r.reason, **r.finding.model_dump(mode="json")} for r in rejected], "stats": {}, **sc}
                for i, n in enumerate((len(sc["found"]), sum(tuple(x) in ctx_bugs for x in sc["found"]), len(sc["false_alarms"]))):
                    total[mode][i] += n
            data["model"] = f"{model} (Kaggle, Ollama {raw['ollama']})"
            out = ROOT / "eval/rag_cases" / case / "results" / f"{name}.json"
            out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            out.with_suffix(".html").write_text(render_html(data), encoding="utf-8")
        a, b = total["norag"], total["rag"]
        ok = s["f1"] >= 0.65 and b[1] >= 4 and b[2] <= 2
        print(f"{model:24} {s['f1']:.3f} ({s['precision']:.2f}/{s['recall']:.2f}, {s['fp']}) | {a[0]}/14, {a[1]}/10, {a[2]} → "
              f"{b[0]}/14, {b[1]}/10, {b[2]} | {errors} | {s['avg_seconds']:.1f} | "
              f"{'sayısal şartlar tamam, açıklamalar elle okunmalı' if ok else 'kuralı geçmiyor'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["export"]:
        export()
    elif len(sys.argv) == 3 and sys.argv[1] == "import":
        import_results(sys.argv[2])
    else:
        sys.exit(__doc__)
