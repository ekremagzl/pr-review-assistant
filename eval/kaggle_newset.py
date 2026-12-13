"""Yeni test setinde iki finalisti Kaggle'da ölçer. Kural: docs/model-secimi.md ("Kural değişikliği"), set: docs/yeni-test-seti-plani.md

    python eval/kaggle_newset.py export
        -> eval/kaggle_newset.ipynb   (Kaggle'a yalnızca bu dosya yüklenir)
    python eval/kaggle_newset.py import kaggle_yeni_sonuc.json
        -> eval/results/K2_*.json, eval/rag_cases/<vaka>/results/K2_*.json/.html, eval/real_cases/results/K2_*.json,
           eval/rag_cases/elle_dogrulama_K2.md (2. şart için elle okuma sayfası); kural tablosu ekrana yazılır

Ölçülenler: Bölüm 1 RAG'sız (20 PR), Bölüm 2 RAG'sız ve RAG'lı (6 vaka), Bölüm 3 RAG'sız ve RAG'lı (15 PR).

RAG bağlamı Kaggle'da botun kendi koduyla (app/rag, defterin içine gömülür) üretilir; bilgisayarda model ya da embedding
çalışmaz. Bölüm 3'ün depoları Kaggle'da codeload.github.com'dan aynı commit'le indirilir. İndekslenen dosyalar, burada
hesaplanan özetle (sha256) karşılaştırılır; tutmazsa o vakanın RAG'lı ölçümü yapılmaz, hata kaydedilir.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "eval"), str(ROOT / "training")]

from app import config  # noqa: E402
from app.review import _HUNK_HEADER, SYSTEM_PROMPT, ReviewResult, build_review_prompt  # noqa: E402
from kaggle_bench import OPTIONS, SETUP, parse  # noqa: E402

MODELS = ["qwen3-coder:30b", "gpt-oss:20b"]
B2_CASES = ["03_library", "04_cargo", "05_clinic", "06_warehouse", "07_tickets", "08_blog"]
TESTSET_B1 = ROOT / "eval" / "testset_v2.json"
TESTSET_B3 = ROOT / "eval" / "real_cases" / "testset_real.json"
MARK = "<<<RAG_BAGLAMI>>>"  # yalnızca istem kalıbını ayırmak için
APP_FILES = ["app/rag/__init__.py", "app/rag/chunker.py", "app/rag/embedder.py", "app/rag/indexer.py",
             "app/rag/retriever.py", "app/rag/store.py"]
PREFIX = "K2_"


# Defterde de aynen çalışan yardımcılar (Kaggle kaynak sınırı 1 MB: Bölüm 3'ün dosyaları deftere konmaz, indirilen arşivden
# ve diff'ten yeniden kurulur; buradaki kontrol ve defterdeki sha256 kontrolü aynı kodu kullanır).
HELPERS = r'''
def digest(files):
    """İndekslenecek dosyaların özeti."""
    return hashlib.sha256(json.dumps(sorted(files.items()), ensure_ascii=False).encode()).hexdigest()

def added_lines(diff, path):
    """diff'te bu dosyaya eklenen satırların yeni dosyadaki numaraları."""
    out, cur, n = set(), None, 0
    for ln in diff.split("\n"):
        if ln.startswith("diff --git "):
            cur, n = ln.split(" b/", 1)[1], 0
        elif cur == path and ln.startswith("@@"):
            n = int(re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", ln)[1])
        elif cur == path and n:
            if ln.startswith("+"):
                out.add(n)
                n += 1
            elif ln.startswith(" "):
                n += 1
    return out

def without_added(text, diff, path):
    """Hatalı fonksiyonun eklenmediği hal (base): eklenen satırlar çıkarılır."""
    drop = added_lines(diff, path)
    return "\n".join(ln for i, ln in enumerate(text.split("\n"), 1) if i not in drop)

def rag_prompt(norag, context):
    """Botun build_review_prompt(diff, bağlam) çıktısı, RAG'sız istemden kurulur."""
    return B["rag_head"] + context + B["rag_mid"] + norag[len(B["norag_head"]):]
'''


def load_b1() -> dict[str, dict]:
    return {c["id"]: c for c in json.loads(TESTSET_B1.read_text(encoding="utf-8"))["cases"]}


def load_b3() -> dict[str, dict]:
    return {c["case"]: {**c, "id": c["case"]} for c in json.loads(TESTSET_B3.read_text(encoding="utf-8"))["cases"]}


# --------------------------------------------------------------------------------------------- dışa aktar
def b2_context(case: str) -> dict:
    from compare_rag import load_case

    folder = ROOT / "eval" / "rag_cases" / case
    info = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    base, head, diff, _, _ = load_case(folder)
    if diff != (folder / "pr.diff").read_text(encoding="utf-8"):
        raise SystemExit(f"{case}: pr.diff güncel değil (check_cases.py çalıştırın)")
    return {"repo": info["repo"], "diff": diff, "head": head, "base": base, "sha": hashlib.sha256(
        json.dumps(sorted(base.items()), ensure_ascii=False).encode()).hexdigest()}


def b3_context(case: dict, rec: dict, h: dict) -> dict:
    from real_data import convert, load_files

    files = load_files(rec["repo"], rec["commit"])
    base, head, diff = convert(rec, files)["bug"]
    if diff != case["diff"]:
        raise SystemExit(f"{case['case']}: dönüştürülen diff testset_real.json'dakinden farklı")
    # defterdeki yeniden kurmanın aynısı: head arşivdeki dosya, base ondan eklenen satırlar çıkarılmış hal
    head2 = {p: files[p] for p in head}
    base2 = {**files, **{p: h["without_added"](head2[p], diff, p) for p in head}}
    if head2 != head or base2 != base:
        raise SystemExit(f"{case['case']}: base/head arşiv ve diff'ten yeniden kurulamıyor")
    return {"repo": rec["repo"], "diff": diff, "paths": sorted(head), "sha": h["digest"](base),
            "head_sha": h["digest"](head), "tarball": f"https://codeload.github.com/{rec['repo']}/tar.gz/{rec['commit']}"}


def build_bench() -> dict:
    sample = build_review_prompt("diff --git a/x.py b/x.py\n", MARK)
    norag_sample = build_review_prompt("diff --git a/x.py b/x.py\n")
    rag_head, rest = sample.split(MARK)
    heads = {"rag_head": rag_head, "rag_mid": rest[:rest.index("```diff")],
             "norag_head": norag_sample[:norag_sample.index("```diff")]}
    h = {"B": heads, "re": re, "json": json, "hashlib": hashlib}
    exec(HELPERS, h)
    items, contexts = [], {}
    for cid, c in load_b1().items():
        items.append({"id": f"b1/{cid}", "prompt": build_review_prompt(c["diff"])})
    for case in B2_CASES:
        contexts[f"b2/{case}"] = ctx = b2_context(case)
        items.append({"id": f"b2/{case}/norag", "prompt": build_review_prompt(ctx["diff"])})
        items.append({"id": f"b2/{case}/rag", "ctx": f"b2/{case}", "norag": f"b2/{case}/norag"})
    recs = {r["instance_id"]: r for r in map(json.loads, open(ROOT / "eval/real_cases/sample.jsonl", encoding="utf-8"))}
    for cid, c in load_b3().items():
        contexts[f"b3/{cid}"] = ctx = b3_context(c, recs[c["instance_id"]], h)
        items.append({"id": f"b3/{cid}/norag", "prompt": build_review_prompt(ctx["diff"])})
        items.append({"id": f"b3/{cid}/rag", "ctx": f"b3/{cid}", "norag": f"b3/{cid}/norag"})
    for key, ctx in contexts.items():
        norag = build_review_prompt(ctx["diff"])
        if h["rag_prompt"](norag, "BAĞLAM\n```python\nx = 1\n```") != build_review_prompt(ctx["diff"], "BAĞLAM\n```python\nx = 1\n```"):
            raise SystemExit(f"{key}: RAG'lı istem RAG'sızdan kurulamıyor")
    app = {p: (ROOT / p).read_text(encoding="utf-8") for p in APP_FILES}
    app["app/__init__.py"] = ""
    # retriever.py yalnızca _HUNK_HEADER'ı alıyor; app.review'un kendisi .env ister, Kaggle'a konmaz
    app["app/review.py"] = f"import re\n\n_HUNK_HEADER = re.compile({_HUNK_HEADER.pattern!r})\n"
    pins = [ln.strip() for ln in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if re.match(r"tree-sitter(-python)?==", ln.strip())]
    return {"system": SYSTEM_PROMPT, "schema": ReviewResult.model_json_schema(), "options": OPTIONS, "models": MODELS,
            "embed_model": config.EMBED_MODEL, "budget": config.RAG_TOKEN_BUDGET, "pins": pins, **heads,
            "app": app, "contexts": contexts, "items": items}


INTRO = """# Yeni test seti: iki finalistin ölçümü (PR İnceleme Asistanı)

**Ayarlar:** Accelerator = **GPU T4 x2**, Internet = **On**. Veri yüklemek gerekmez: istemler, botun RAG kodu ve küçük vakalar
defterin içinde; Bölüm 3'ün 15 deposu (~60 MB) çalışırken GitHub'dan indirilir.
**Çalıştırma:** Save Version → Save & Run All. Bitince **Output** bölümünden `kaggle_yeni_sonuc.json` dosyasını indirin.
Önce RAG bağlamları üretilir (embedding modeli, birkaç dakika), sonra iki model sırayla iner, ölçülür ve silinir.
Bir adım hata verirse kaydedilir ve sıradakine geçilir. Tahmini süre: 1 saatten az."""

APP = """import sys, hashlib
subprocess.run([sys.executable, "-m", "pip", "install", "-q", *B["pins"]], check=True)
for path, text in B["app"].items():
    p = "/tmp/botkod/" + path
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(text)
sys.path.insert(0, "/tmp/botkod")
from app.rag.embedder import OllamaEmbedder
from app.rag.indexer import index_files, python_files_from_tarball
from app.rag.retriever import retrieve
from app.rag.store import MemoryStore
import re
""" + HELPERS + """
print("bot kodu hazır:", len(B["app"]), "dosya")"""

CONTEXTS = """OUT = "/kaggle/working/kaggle_yeni_sonuc.json"
res = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"ollama": VERSION, "options": B["options"], "budget": B["budget"],
                                                        "embed_model": B["embed_model"], "contexts": {}, "models": {}}
todo = [k for k in B["contexts"] if "rendered" not in res["contexts"].get(k, {})]
if todo:
    subprocess.run(["ollama", "pull", B["embed_model"]], check=True)
    emb = OllamaEmbedder("http://127.0.0.1:11434", B["embed_model"])
for key in todo:
    c, t = B["contexts"][key], time.perf_counter()
    try:
        if "tarball" in c:
            with urllib.request.urlopen(c["tarball"], timeout=300) as r:
                data = r.read()
            files = {p: s.replace("\\r\\n", "\\n") for p, s in python_files_from_tarball(data).items()}
            head = {p: files[p] for p in c["paths"]}
            base = {**files, **{p: without_added(head[p], c["diff"], p) for p in c["paths"]}}
            if digest(head) != c["head_sha"]:
                raise RuntimeError("PR dosyaları bilgisayardakinden farklı (sha256 tutmuyor)")
        else:
            base, head = c["base"], c["head"]
        if digest(base) != c["sha"]:
            raise RuntimeError("indekslenecek dosyalar bilgisayardakinden farklı (sha256 tutmuyor)")
        store = MemoryStore()
        n = index_files(store, emb, c["repo"], "base", base)
        t_index = time.perf_counter() - t
        ctx = retrieve(c["diff"], head, store, emb, c["repo"], "base", B["budget"])
        res["contexts"][key] = {
            "rendered": ctx.render(), "tokens": ctx.tokens, "chunks": n, "files": len(base),
            "index_seconds": round(t_index, 1), "seconds": round(time.perf_counter() - t - t_index, 1),
            "items": [{"file": it.chunk.file, "name": it.chunk.name, "start": it.chunk.start_line, "end": it.chunk.end_line,
                       "reason": it.reason, "detail": it.detail, "code": it.chunk.code} for it in ctx.items]}
        print(f"{key:40} {n:5} parça, {len(ctx.items)} bağlam, ~{ctx.tokens} token, {time.perf_counter() - t:.0f} sn", flush=True)
    except Exception as e:
        res["contexts"][key] = {"error": f"{type(e).__name__}: {e}"[:400]}
        print(key, "HATA", res["contexts"][key]["error"], flush=True)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
subprocess.run(["ollama", "stop", B["embed_model"]])
print("bağlam hatası:", [k for k, v in res["contexts"].items() if "error" in v])"""

RUN = """PROMPTS = {it["id"]: it["prompt"] for it in B["items"] if "prompt" in it}

def prompt_of(it):
    if "prompt" in it:
        return it["prompt"]
    c = res["contexts"].get(it["ctx"], {})
    if "rendered" not in c:
        raise RuntimeError("bağlam üretilemedi: " + c.get("error", "yok"))
    # bot da böyle yapar: bağlam boşsa RAG'sız istem gider
    return rag_prompt(PROMPTS[it["norag"]], c["rendered"]) if c["rendered"] else PROMPTS[it["norag"]]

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
                m["items"][it["id"]] = r = ask(model, prompt_of(it))
                print(f'{it["id"]:40} {r["seconds"]:6} sn  {r["input_tokens"]}+{r["output_tokens"]} token  {r["done_reason"]}', flush=True)
            except Exception as e:
                m["items"][it["id"]] = {"error": f"{type(e).__name__}: {e}"[:400]}
                print(it["id"], "HATA", m["items"][it["id"]]["error"], flush=True)
            json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
        try:  # modelin ne kadarı GPU'da: size_vram / size
            m["ps"] = [{k: x.get(k) for k in ("name", "size", "size_vram", "digest")} for x in api("/api/ps")["models"]]
            print(m["ps"])
        except Exception as e:
            print("ps okunamadı", e)
        subprocess.run(["ollama", "stop", model])
    subprocess.run(["ollama", "rm", model], capture_output=True)  # disk dolmasın (yalnızca Kaggle'daki kopya)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
print("bitti ->", OUT)"""


def export():
    bench = build_bench()
    data = json.dumps(bench, ensure_ascii=True).replace("'", "\\u0027")
    cells = [("markdown", INTRO), ("code", SETUP),
             ("code", f"B = json.loads(r'''{data}''')\nprint(len(B['items']), 'istem,', len(B['contexts']), 'bağlam')"),
             ("code", APP), ("code", CONTEXTS), ("code", RUN)]
    nb = {"cells": [{"cell_type": t, "metadata": {}, "source": s.splitlines(keepends=True),
                     **({"execution_count": None, "outputs": []} if t == "code" else {})} for t, s in cells],
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
          "nbformat": 4, "nbformat_minor": 4}
    out = ROOT / "eval" / "kaggle_newset.ipynb"
    out.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(bench['items'])} istem x {len(MODELS)} model, {len(bench['contexts'])} bağlam, "
          f"defter {out.stat().st_size / 1e6:.1f} MB -> {out.relative_to(ROOT)}")


# ------------------------------------------------------------------------------------------------ içe aktar
def run_of(model: str, items: dict, ids: dict[str, str], provider: str = "kaggle-ollama") -> tuple[dict, int]:
    """ids: {vaka: istem kimliği}. score.py biçiminde çalıştırma ve hata sayısı."""
    run, errors = {"name": PREFIX + model, "provider": provider, "model": model, "results": {}}, 0
    for cid, iid in ids.items():
        it = items.get(iid)
        result, err = parse(it)
        errors += bool(err)
        it = it or {}
        run["results"][cid] = {"seconds": it.get("seconds", 0), "findings": [f.model_dump(mode="json") for f in result.findings],
                               "error": err, "model_used": model,
                               "stats": {k: it.get(k, 0) for k in ("input_tokens", "output_tokens")}}
    return run, errors


def any_category(testset: dict) -> dict:
    """Kategoriye bakmadan eşleşme için: her hata dört kategoriden biriyle eşleşebilir."""
    from score import CATEGORIES
    return {k: {**c, "bugs": [{**b, "categories": [*b["categories"], *(x for x in CATEGORIES if x not in b["categories"])]}
                              for b in c["bugs"]]} for k, c in testset.items()}


def import_results(path: str, prefix: str = PREFIX):
    """prefix: sonuç dosyalarının ön eki; elle doğrulama sayfası elle_dogrulama_<önek>.md olur (Gemini: G2_)."""
    from compare_rag import load_case, render_html, score
    from score import score_run, validated_run

    from app.validate import validate_result

    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    bad_ctx = {k: v["error"] for k, v in raw["contexts"].items() if "error" in v}
    print(f"Ollama {raw['ollama']}, bağlam: {len(raw['contexts']) - len(bad_ctx)} tamam, hatalı: {bad_ctx or 'yok'}")
    b1, b3 = load_b1(), load_b3()
    (ROOT / "eval/real_cases/results").mkdir(exist_ok=True)
    sheet = ["# 2. şart için elle doğrulama (Bölüm 2, RAG'lı)\n",
             "Her bağlam hatası için ±3 satırdaki bütün bulgular. Hatayı doğru açıklayan bulgu varsa **bulundu** işaretlenir "
             "(kural: `docs/model-secimi.md`). Puanlayıcının eşleştirdiği bulgu ★ ile gösterildi.\n"]
    rows = []
    for model, m in raw["models"].items():
        if m.get("error") or not m["items"]:
            print(f"{model}: ÇALIŞMADI {m.get('error', 'sonuç yok')[:120]}")
            continue
        name, items, errors = prefix + model.replace(":", "_").replace("/", "_"), m["items"], 0
        provider = raw.get("provider", "kaggle-ollama")
        # Bölüm 1
        run, e = run_of(model, items, {cid: f"b1/{cid}" for cid in b1}, provider)
        errors += e
        run = {**run, "name": name}
        (ROOT / "eval/results" / f"{name}.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
        v = validated_run(run, b1)
        s1, s1_any = score_run(v, b1), score_run(v, any_category(b1))
        # Bölüm 3
        s3 = {}
        for mode in ("norag", "rag"):
            run3, e = run_of(model, items, {cid: f"b3/{cid}/{mode}" for cid in b3}, provider)
            errors += e
            run3 = {**run3, "name": f"{name}_{mode}"}
            (ROOT / "eval/real_cases/results" / f"{name}_{mode}.json").write_text(
                json.dumps(run3, ensure_ascii=False, indent=1), encoding="utf-8")
            s3[mode] = score_run(validated_run(run3, b3), b3)
        # Bölüm 2
        tot = {mode: {"found": 0, "ctx": 0, "fp": 0} for mode in ("norag", "rag")}
        n_ctx = 0
        sheet.append(f"\n## {model}\n")
        for case in B2_CASES:
            folder = ROOT / "eval/rag_cases" / case
            info = json.loads((folder / "case.json").read_text(encoding="utf-8"))
            _, _, diff, bugs, _ = load_case(folder)
            bugs = [{**b, "note": info["notes"].get(f"{b['file']}:{b['line']}", "")} for b in bugs]
            ctx_bugs = [b for b in bugs if b["needs_context"]]
            n_ctx += len(ctx_bugs)
            c = raw["contexts"].get(f"b2/{case}", {})
            data = {"case": case, "description": info["description"], "budget": raw["budget"],
                    "model": f"{model} ({raw.get('source') or 'Kaggle, Ollama ' + raw['ollama']})", "bugs": bugs, "modes": {},
                    "context": {"tokens": c.get("tokens", 0), "seconds": c.get("seconds", 0),
                                "rendered": c.get("rendered", ""), "items": c.get("items", [])}}
            for mode in ("norag", "rag"):
                it = items.get(f"b2/{case}/{mode}")
                result, err = parse(it)
                errors += bool(err)
                kept, rejected = validate_result(result, diff)
                findings = [f.model_dump(mode="json") for f in kept.findings]
                sc = score(bugs, findings)
                data["modes"][mode] = {
                    "seconds": (it or {}).get("seconds", 0), "summary": kept.summary, "findings": findings, "error": err,
                    "rejected": [{"reason": r.reason, **r.finding.model_dump(mode="json")} for r in rejected], "stats": {}, **sc}
                found = {tuple(x) for x in sc["found"]}
                tot[mode]["found"] += len(found)
                tot[mode]["ctx"] += sum((b["file"], b["line"]) in found for b in ctx_bugs)
                tot[mode]["fp"] += len(sc["false_alarms"])
            out = folder / "results" / f"{name}.json"
            out.parent.mkdir(exist_ok=True)
            out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            out.with_suffix(".html").write_text(render_html(data), encoding="utf-8")
            rag = data["modes"]["rag"]
            for b in ctx_bugs:
                key = f"{b['file']}:{b['line']}"
                paired = rag["pairs"].get(key)
                near = [f for f in rag["findings"] if f["file"] == b["file"] and abs(f["line"] - b["line"]) <= 3]
                sheet.append(f"### {case} `{key}` — puanlayıcı: {'eşleşti' if paired else 'eşleşmedi'}\n\n**Hata:** {b['note']}\n")
                sheet += [f"- {'★ ' if f is paired else ''}satır {f['line']} [{f['category']}] **{f['title']}** — "
                          f"{f['explanation']}" for f in near] or ["- (±3 satırda bulgu yok)"]
                sheet.append("\n- [ ] bulundu\n")
        rows.append((model, s1, s1_any, tot, n_ctx, s3, errors))

    sheet_path = ROOT / "eval/rag_cases" / f"elle_dogrulama_{prefix.rstrip('_')}.md"
    sheet_path.write_text("\n".join(sheet), encoding="utf-8")
    print(f"\n{'model':18} | B1 F1 (P/R, FP) | B1 kategorisiz F1 | B2 RAG'sız: hata, bağlam, FP | B2 RAG'lı: hata, bağlam, FP "
          f"| B3 F1 RAG'sız → RAG'lı | hata")
    for model, s1, s1a, tot, n_ctx, s3, errors in rows:
        a, b = tot["norag"], tot["rag"]
        print(f"{model:18} | {s1['f1']:.3f} ({s1['precision']:.2f}/{s1['recall']:.2f}, {s1['fp']}) | {s1a['f1']:.3f} | "
              f"{a['found']}/42, {a['ctx']}/{n_ctx}, {a['fp']} | {b['found']}/42, {b['ctx']}/{n_ctx}, {b['fp']} | "
              f"{s3['norag']['f1']:.3f} → {s3['rag']['f1']:.3f} | {errors}")
        c1, c2, c3 = s1["f1"] >= 0.65, b["ctx"] >= 0.4 * n_ctx, b["fp"] <= len(B2_CASES)
        print(f"   şartlar (2. şart puanlayıcıya göre, elle doğrulanacak): 1 {'✓' if c1 else '✗'}  2 {'✓' if c2 else '✗'}  "
              f"3 {'✓' if c3 else '✗'}")
    print(f"elle doğrulama sayfası -> {sheet_path.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["export"]:
        export()
    elif len(sys.argv) == 3 and sys.argv[1] == "import":
        import_results(sys.argv[2])
    else:
        sys.exit(__doc__)
