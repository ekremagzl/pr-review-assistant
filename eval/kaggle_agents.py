"""Doğrulayıcı ajanın (app/agents.py) Kaggle ölçümü: iki ajanlı inceleme tek ajana göre ne kazandırıyor?

    python eval/kaggle_agents.py export
        -> eval/kaggle_agents.ipynb   (Kaggle'a yalnızca bu dosya yüklenir)
    python eval/kaggle_agents.py import kaggle_ajan_sonuc.json
        -> eval/results/ajan_dogrulayici.json (her bulgunun kararı ve gerekçesi),
           eval/rag_cases/elle_dogrulama_ajan.md (elle doğrulanmış bağlam hatalarından etkilenenler), ekrana tablo

İnceleyici ajan YENİDEN ÇALIŞTIRILMAZ: gpt-oss:20b'nin 10 Aralık ölçümündeki (eval/kaggle_yeni_sonuc.json) cevapları aynen
alınır, botun doğrulama katmanından geçirilir ve doğrulayıcıya verilir. Böylece fark yalnızca doğrulayıcıdan gelir ve
"önce" sütunu dünkü sonuçların kendisidir. RAG'lı istemlerde doğrulayıcı da aynı bağlamı görür (bottaki gibi).
Ayarlar ölçümdekiyle aynı: aynı model, think=low, temperature 0, seed 42, num_ctx 8192.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "eval"), str(ROOT / "training")]

from app.agents import REASON_VERIFIER, VERIFIER_SYSTEM_PROMPT, VerifyResult, apply_verdicts, build_verify_prompt  # noqa: E402
from app.review import ReviewResult  # noqa: E402
from app.validate import validate_result  # noqa: E402
from kaggle_bench import OPTIONS, SETUP, parse  # noqa: E402
from kaggle_newset import B2_CASES, load_b1, load_b3  # noqa: E402

MODEL = "gpt-oss:20b"
SOURCE = ROOT / "eval" / "kaggle_yeni_sonuc.json"
HAND = ROOT / "eval" / "rag_cases" / "elle_dogrulama_K2_kararlar.json"


def diff_of(iid: str, b1: dict, b3: dict) -> str:
    part, case = iid.split("/")[:2]
    if part == "b1":
        return b1[case]["diff"]
    if part == "b3":
        return b3[case]["diff"]
    return (ROOT / "eval" / "rag_cases" / case / "pr.diff").read_text(encoding="utf-8")


def context_of(iid: str, raw: dict) -> str | None:
    """Ölçümde istem nasıl kurulduysa: RAG'lı istemde bağlam, boşsa bağlamsız."""
    if not iid.endswith("/rag"):
        return None
    return raw["contexts"]["/".join(iid.split("/")[:2])].get("rendered") or None


def reviewer_outputs() -> tuple[dict, dict[str, tuple[ReviewResult, str, str | None, dict]]]:
    """İnceleyicinin kayıtlı cevapları, doğrulama katmanından geçmiş: {istem: (sonuç, diff, bağlam, ham kayıt)}"""
    raw = json.loads(SOURCE.read_text(encoding="utf-8"))
    b1, b3 = load_b1(), load_b3()
    out = {}
    for iid, item in raw["models"][MODEL]["items"].items():
        diff = diff_of(iid, b1, b3)
        result, _ = parse(item)
        kept, _ = validate_result(result, diff)
        out[iid] = (kept, diff, context_of(iid, raw), item)
    return raw, out


# --------------------------------------------------------------------------------------------- dışa aktar
INTRO = """# Doğrulayıcı ajan ölçümü (PR İnceleme Asistanı)

**Ayarlar:** Accelerator = **GPU T4 x2**, Internet = **On**. Veri yüklemek gerekmez: istemler defterin içinde.
**Çalıştırma:** Save Version → Save & Run All. Bitince **Output** bölümünden `kaggle_ajan_sonuc.json` dosyasını indirin.
İnceleyici ajan yeniden çalışmaz (dünkü cevaplar kullanılır); yalnızca doğrulayıcı ajan, bulgusu olan istemlerde çalışır.
Tahmini süre: 30 dakikadan az."""

RUN = """OUT = "/kaggle/working/kaggle_ajan_sonuc.json"
res = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"ollama": VERSION, "options": B["options"], "model": B["model"], "items": {}}

def ask(prompt):
    body = {"model": B["model"], "stream": False, "format": B["schema"], "options": B["options"], "keep_alive": "30m",
            "think": "low", "messages": [{"role": "system", "content": B["system"]}, {"role": "user", "content": prompt}]}
    d = api("/api/chat", body)
    return {"content": d["message"]["content"], "done_reason": d.get("done_reason"),
            "seconds": round((d["total_duration"] - d.get("load_duration", 0)) / 1e9, 1),
            "input_tokens": d.get("prompt_eval_count", 0), "output_tokens": d.get("eval_count", 0)}

todo = [it for it in B["items"] if "content" not in res["items"].get(it["id"], {})]
if todo:
    print("==", B["model"], "iniyor", flush=True)
    subprocess.run(["ollama", "pull", B["model"]], check=True)
for it in todo:
    try:
        res["items"][it["id"]] = r = ask(it["prompt"])
        print(f'{it["id"]:40} {it["n"]:2} bulgu {r["seconds"]:6} sn  {r["input_tokens"]}+{r["output_tokens"]} token  {r["done_reason"]}', flush=True)
    except Exception as e:
        res["items"][it["id"]] = {"error": f"{type(e).__name__}: {e}"[:400]}
        print(it["id"], "HATA", res["items"][it["id"]]["error"], flush=True)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
subprocess.run(["ollama", "stop", B["model"]])
json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
print("bitti ->", OUT, "hata:", [k for k, v in res["items"].items() if "error" in v])"""


def export():
    _, outs = reviewer_outputs()
    items = [{"id": iid, "n": len(r.findings), "prompt": build_verify_prompt(diff, r.findings, ctx)}
             for iid, (r, diff, ctx, _) in outs.items() if r.findings]
    bench = {"system": VERIFIER_SYSTEM_PROMPT, "schema": VerifyResult.model_json_schema(), "options": OPTIONS,
             "model": MODEL, "items": items}
    data = json.dumps(bench, ensure_ascii=True).replace("'", "\\u0027")
    cells = [("markdown", INTRO), ("code", SETUP),
             ("code", f"B = json.loads(r'''{data}''')\nprint(len(B['items']), 'istem')"), ("code", RUN)]
    nb = {"cells": [{"cell_type": t, "metadata": {}, "source": s.splitlines(keepends=True),
                     **({"execution_count": None, "outputs": []} if t == "code" else {})} for t, s in cells],
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
          "nbformat": 4, "nbformat_minor": 4}
    out = ROOT / "eval" / "kaggle_agents.ipynb"
    out.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)} istem ({sum(it['n'] for it in items)} bulgu; bulgusuz {len(outs) - len(items)} istem atlandı), "
          f"defter {out.stat().st_size / 1e6:.2f} MB -> {out.relative_to(ROOT)}")


# ------------------------------------------------------------------------------------------------ içe aktar
def as_run(name: str, ids: dict[str, str], results: dict[str, ReviewResult], seconds: dict[str, float]) -> dict:
    return {"name": name, "model": MODEL, "results": {
        cid: {"seconds": seconds.get(iid, 0), "findings": [f.model_dump(mode="json") for f in results[iid].findings]}
        for cid, iid in ids.items()}}


def import_results(path: str):
    from compare_rag import load_case, score
    from score import score_run

    agent = json.loads(Path(path).read_text(encoding="utf-8"))
    _, outs = reviewer_outputs()
    before = {iid: r for iid, (r, *_) in outs.items()}
    after, errors, log = {}, [], {}
    t_review = {iid: item.get("seconds", 0) for iid, (_, _, _, item) in outs.items()}
    t_verify = {iid: agent["items"].get(iid, {}).get("seconds", 0) for iid in outs}
    for iid, r in before.items():
        if not r.findings:
            after[iid] = r
            continue
        it = agent["items"].get(iid, {})
        try:
            verify = VerifyResult.model_validate_json(it["content"])
        except (KeyError, ValueError) as e:  # bottaki gibi: doğrulayıcı çalışmazsa bulgular olduğu gibi kalır
            errors.append(iid)
            after[iid], log[iid] = r, {"error": it.get("error") or f"{it.get('done_reason')}: {e}"[:300]}
            continue
        after[iid], rejected = apply_verdicts(r, verify)
        log[iid] = {"kept": [f.model_dump(mode="json") for f in after[iid].findings],
                    "dropped": [{"reason": x.reason, **x.finding.model_dump(mode="json")} for x in rejected]}
    (ROOT / "eval/results/ajan_dogrulayici.json").write_text(
        json.dumps({"model": MODEL, "ollama": agent.get("ollama"), "items": log}, ensure_ascii=False, indent=1),
        encoding="utf-8")

    b1, b3 = load_b1(), load_b3()
    rows = {}
    for label, res in (("tek ajan", before), ("iki ajan", after)):
        sec = t_review if label == "tek ajan" else {k: t_review[k] + t_verify[k] for k in t_review}
        s1 = score_run(as_run(label, {c: f"b1/{c}" for c in b1}, res, sec), b1)
        s3 = {m: score_run(as_run(label, {c: f"b3/{c}/{m}" for c in b3}, res, sec), b3) for m in ("norag", "rag")}
        b2 = {m: {"found": 0, "ctx": 0, "fp": 0, "sec": []} for m in ("norag", "rag")}
        for case in B2_CASES:
            _, _, _, bugs, _ = load_case(ROOT / "eval/rag_cases" / case)
            ctx_bugs = {(b["file"], b["line"]) for b in bugs if b["needs_context"]}
            for m in ("norag", "rag"):
                iid = f"b2/{case}/{m}"
                sc = score(bugs, [f.model_dump(mode="json") for f in res[iid].findings])
                found = {tuple(x) for x in sc["found"]}
                b2[m]["found"] += len(found)
                b2[m]["ctx"] += len(found & ctx_bugs)
                b2[m]["fp"] += len(sc["false_alarms"])
                b2[m]["sec"].append(sec[iid])
        rows[label] = (s1, b2, s3)

    print(f"Doğrulayıcı: {len(agent['items'])} istem, ayrıştırılamayan {len(errors)} {errors or ''}")
    print(f"\n{'':9} | B1 F1 (P/R) TP/FP/FN | B2 RAG'sız: hata, bağlam, FP | B2 RAG'lı: hata, bağlam, FP "
          f"| B3 F1 RAG'sız → RAG'lı (FP) | ort. sn B1/B2 RAG'lı/B3 RAG'lı")
    for label, (s1, b2, s3) in rows.items():
        a, b = b2["norag"], b2["rag"]
        print(f"{label:9} | {s1['f1']:.3f} ({s1['precision']:.2f}/{s1['recall']:.2f}) {s1['tp']}/{s1['fp']}/{s1['fn']} | "
              f"{a['found']}/42, {a['ctx']}, {a['fp']} | {b['found']}/42, {b['ctx']}, {b['fp']} | "
              f"{s3['norag']['f1']:.3f} → {s3['rag']['f1']:.3f} ({s3['norag']['fp']} → {s3['rag']['fp']}) | "
              f"{s1['avg_seconds']:.1f} / {sum(b['sec']) / len(b['sec']):.1f} / {s3['rag']['avg_seconds']:.1f}")
    print("(B2 bağlam sütunu puanlayıcıya göre; elle doğrulanmış hali aşağıda)")
    hand_check(before, after, log)


def hand_check(before: dict, after: dict, log: dict):
    """2. şart (elle doğrulanmış bağlam hatası): dünkü D kararlarından hangileri doğrulayıcıdan etkilendi?

    Bir hatanın ±3 satırındaki bulguların hepsi elendiyse hata artık bulunamıyor (kesin kayıp). Bir kısmı elendiyse,
    doğru açıklayan bulgunun kalıp kalmadığı elle okunmalı; sayfa bu hataları gerekçeleriyle listeler."""
    hand = json.loads(HAND.read_text(encoding="utf-8"))[MODEL]
    sheet = ["# Doğrulayıcı ajan: elle doğrulanmış bağlam hatalarına etkisi (gpt-oss:20b, Bölüm 2 RAG'lı)\n",
             "Dünkü elle doğrulamada **D** (doğru bulundu) olan hatalar. Her hata için ±3 satırdaki bulgular ve doğrulayıcının "
             "kararı. **Kısmen** olanlarda doğru açıklayan bulgunun kalıp kalmadığı okunup işaretlenir.\n"]
    counts = {"etkilenmedi": 0, "kısmen": 0, "kayboldu": 0}
    for case, key, verdict, _, note in hand:
        if verdict != "D":
            continue
        path, line = key.rsplit(":", 1)
        iid = f"b2/{case}/rag"
        near = lambda fs: [f for f in fs if f.file == path and abs(f.line - int(line)) <= 3]  # noqa: E731
        n_before, n_after = len(near(before[iid].findings)), len(near(after[iid].findings))
        status = "etkilenmedi" if n_after == n_before else "kayboldu" if n_after == 0 else "kısmen"
        counts[status] += 1
        if status == "etkilenmedi":
            continue
        dropped = [d for d in log.get(iid, {}).get("dropped", []) if d["file"] == path and abs(d["line"] - int(line)) <= 3]
        sheet.append(f"### {case} `{key}` — {status}\n\n**Hata (dünkü not):** {note}\n")
        sheet += [f"- ELENDİ satır {d['line']} **{d['title']}** — {d['explanation']}\n  - *Doğrulayıcı:* {d['reason'].removeprefix(REASON_VERIFIER + ': ')}"
                  for d in dropped]
        sheet += [f"- kaldı satır {f.line} **{f.title}** — {f.explanation}" for f in near(after[iid].findings)]
        sheet.append("\n- [ ] doğru açıklayan bulgu kaldı\n" if status == "kısmen" else "")
    total = sum(counts.values())
    sheet.insert(2, f"**Özet:** {total} D hatasından {counts['etkilenmedi']} etkilenmedi, {counts['kısmen']} kısmen, "
                    f"{counts['kayboldu']} kayboldu.\n")
    (ROOT / "eval/rag_cases/elle_dogrulama_ajan.md").write_text("\n".join(sheet), encoding="utf-8")
    print(f"Elle doğrulanmış {total} D hatası: {counts} -> eval/rag_cases/elle_dogrulama_ajan.md")
    print(f"2. şart için üst sınır: {counts['etkilenmedi'] + counts['kısmen']}/30, alt sınır: {counts['etkilenmedi']}/30")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["export"]:
        export()
    elif len(sys.argv) == 3 and sys.argv[1] == "import":
        import_results(sys.argv[2])
    else:
        sys.exit(__doc__)
