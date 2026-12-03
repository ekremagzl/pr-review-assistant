"""Aynı PR'ı RAG'sız ve RAG'lı inceleyip sonuçları yan yana gösterir.

Bir RAG vakası bir klasördür (eval/rag_cases/<vaka>/):
  base/     reponun PR'dan önceki hali (indekslenir)
  head/     PR'da değişen dosyaların yeni hali; hatalı satırlarda işaret var:
              # BUG(security)        -> diff'e bakınca görülen hata
              # BUG(security, ctx)   -> ancak repodaki başka koda bakınca anlaşılan hata
  case.json repo adı, açıklama, her hata için kısa not

Script işaretleri siler, gerçek bir git diff'i üretir, base'i indeksler (PostgreSQL + pgvector),
bağlamı getirir ve modeli iki kez çalıştırır: bağlamsız ve bağlamlı. İkisi de bot ile aynı kodu kullanır
(review_diff + validate_result). Puanlama eval/score.py ile aynı: satır ±3 ve aynı kategori.

Kullanım (proje klasöründen):
    python eval/compare_rag.py --provider ollama --model pr-reviewer-7b-v2
    python eval/compare_rag.py --provider gemini
Çıktı: eval/rag_cases/<vaka>/results/<ad>.json ve <ad>.html (tarayıcıda açılır)
"""

import argparse
import asyncio
import hashlib
import html
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
CASES = ROOT / "eval" / "rag_cases"


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--case", default="01_shop_admin")
    p.add_argument("--provider", default="ollama", choices=["ollama", "gemini"])
    p.add_argument("--model", default="", help="boşsa sağlayıcının varsayılanı")
    p.add_argument("--name", default="", help="çıktı dosyasının adı (varsayılan: model adı)")
    p.add_argument("--budget", type=int, default=0, help="bağlam token bütçesi (varsayılan: RAG_TOKEN_BUDGET)")
    p.add_argument("--only", choices=["norag", "rag"], help="sadece bir modu çalıştır; diğeri önceki sonuçtan alınır")
    p.add_argument("--rescore", action="store_true",
                   help="modeli çalıştırmadan, kayıtlı bulguları güncel etiketlerle yeniden puanla (results/*.json)")
    return p.parse_args()


def load_case(folder: Path):
    from build_testset import make_diff, parse_labels
    from app.rag.indexer import python_files_from_dir

    base = python_files_from_dir(folder / "base")
    head, bugs, diffs = {}, [], []
    for f in sorted((folder / "head").rglob("*.py")):
        path = f.relative_to(folder / "head").as_posix()
        lines, labels = parse_labels(f.read_text(encoding="utf-8"))
        head[path] = "\n".join(lines) + "\n"
        before = base[path].splitlines() if path in base else None
        diffs.append(make_diff(path, before, lines))
        bugs += [{"file": path, **lb} for lb in labels if lb["kind"] == "BUG"]
    commit = hashlib.sha1("".join(f"{p}\n{s}" for p, s in sorted(base.items())).encode()).hexdigest()[:12]
    return base, head, "".join(diffs), bugs, commit


def score(bugs: list[dict], findings: list[dict]) -> dict:
    """eval/score.py'deki eşleştirme, dosya dosya."""
    from score import match_case

    from score import _near

    found, fps, pairs = [], [], {}
    for path in sorted({b["file"] for b in bugs} | {f["file"] for f in findings}):
        case = {"bugs": [b for b in bugs if b["file"] == path], "maybe": []}
        file_findings = [f for f in findings if f["file"] == path]
        m = match_case(case, file_findings)
        found += [(path, b["line"]) for b in m["found"]]
        fps += m["false_alarms"]
        # Sayfada her hatanın yanında hangi bulgunun eşleştiğini göstermek için aynı eşleştirmeyi
        # (en yakın satır önce, her bulgu ve her hata en fazla bir kez) burada da kuruyoruz.
        used = set()
        for _, fi, bug in sorted((abs(f["line"] - b["line"]), fi, b["line"]) for fi, f in enumerate(file_findings)
                                 for b in case["bugs"] if _near(f, b) and b in m["found"]):
            if fi not in used and f"{path}:{bug}" not in pairs:
                used.add(fi)
                pairs[f"{path}:{bug}"] = file_findings[fi]
    return {"found": found, "false_alarms": fps, "pairs": pairs}


async def run_mode(llm, diff: str, context: str | None) -> dict:
    from app.review import review_diff
    from app.validate import validate_result

    start = time.perf_counter()
    result = await review_diff(diff, llm, context)
    seconds = time.perf_counter() - start
    kept, rejected = validate_result(result, diff)
    return {
        "seconds": round(seconds, 1),
        "summary": kept.summary,
        "findings": [f.model_dump(mode="json") for f in kept.findings],
        "rejected": [{"reason": r.reason, **r.finding.model_dump(mode="json")} for r in rejected],
        "stats": getattr(llm, "last_stats", {}),
    }


async def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    os.environ["LLM_PROVIDER"] = args.provider  # app.config import edilmeden önce
    if args.model:
        os.environ["LLM_MODEL"] = args.model

    from app import config
    from app.llm import get_llm_client
    from app.rag.indexer import index_files
    from app.rag.retriever import retrieve
    from app.rag.service import new_embedder, new_store

    folder = CASES / args.case
    info = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    base, head, diff, bugs, commit = load_case(folder)
    if args.rescore:
        for out in sorted((folder / "results").glob("*.json")):
            data = json.loads(out.read_text(encoding="utf-8"))
            data["bugs"] = [{**b, "note": info["notes"].get(f"{b['file']}:{b['line']}", "")} for b in bugs]
            for mode in data["modes"].values():
                mode.update(score(bugs, mode["findings"]))
            out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            out.with_suffix(".html").write_text(render_html(data), encoding="utf-8")
            print(out.name, {m: f"{len(v['found'])}/{len(bugs)} hata, {len(v['false_alarms'])} FP"
                             for m, v in data["modes"].items()})
        return
    (folder / "pr.diff").write_text(diff, encoding="utf-8", newline="\n")
    budget = args.budget or config.RAG_TOKEN_BUDGET

    store, embedder = new_store(), new_embedder()
    n = index_files(store, embedder, info["repo"], commit, base)
    print(f"İndeks: {info['repo']}@{commit} " + ("(hazırdı)" if n < 0 else f"({len(base)} dosya, {n} parça)"))
    t0 = time.perf_counter()
    ctx = retrieve(diff, head, store, embedder, info["repo"], commit, budget)
    retrieve_s = time.perf_counter() - t0
    store.close()
    print(f"Bağlam: {len(ctx.items)} parça, ~{ctx.tokens} token, {retrieve_s:.1f} sn")
    for it in ctx.items:
        print(f"  - {it.chunk.file}:{it.chunk.start_line}-{it.chunk.end_line} {it.chunk.name} — {it.reason} {it.detail}")

    llm = get_llm_client()
    name = args.name or llm.name.replace("/", "_").replace(":", "_")
    out = folder / "results" / f"{name}.json"
    out.parent.mkdir(exist_ok=True)
    previous = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}

    modes = {}
    for mode in ("norag", "rag"):
        if args.only and args.only != mode and mode in previous.get("modes", {}):
            modes[mode] = previous["modes"][mode]
            print(f"{mode}: önceki sonuç kullanıldı")
            continue
        print(f"{mode}: {llm.name} çalışıyor...", flush=True)
        modes[mode] = await run_mode(llm, diff, ctx.render() if mode == "rag" else None)
        modes[mode].update(score(bugs, modes[mode]["findings"]))
        print(f"  {len(modes[mode]['found'])}/{len(bugs)} hata, {len(modes[mode]['false_alarms'])} yanlış alarm, "
              f"{modes[mode]['seconds']} sn")

    data = {
        "case": args.case, "description": info["description"], "model": llm.name, "budget": budget,
        "bugs": [{**b, "note": info["notes"].get(f"{b['file']}:{b['line']}", "")} for b in bugs],
        "context": {
            "tokens": ctx.tokens, "seconds": round(retrieve_s, 1), "rendered": ctx.render(),
            "items": [{"file": it.chunk.file, "name": it.chunk.name, "start": it.chunk.start_line,
                       "end": it.chunk.end_line, "reason": it.reason, "detail": it.detail, "code": it.chunk.code}
                      for it in ctx.items],
        },
        "modes": modes,
    }
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    page = out.with_suffix(".html")
    page.write_text(render_html(data), encoding="utf-8")
    print(f"-> {out.relative_to(ROOT)}\n-> {page.relative_to(ROOT)}")


# ----------------------------------------------------------------------------------------------- HTML
def _match_for(bug: dict, mode: dict) -> dict | None:
    return mode.get("pairs", {}).get(f"{bug['file']}:{bug['line']}")


def _cell(f: dict | None) -> str:
    if f is None:
        return '<td class="miss">✗ bulamadı</td>'
    return (f'<td class="hit">✓ <b>{html.escape(f["title"])}</b>'
            f'<div class="expl">{html.escape(f["explanation"])}</div></td>')


def render_html(d: dict) -> str:
    e = html.escape
    no, yes = d["modes"]["norag"], d["modes"]["rag"]

    def counts(mode, ctx):
        bugs = [b for b in d["bugs"] if b["needs_context"] == ctx]
        return sum(_match_for(b, mode) is not None for b in bugs), len(bugs)

    rows = []
    for b in sorted(d["bugs"], key=lambda b: (not b["needs_context"], b["file"], b["line"])):
        kind = '<span class="tag ctx">bağlam gerekir</span>' if b["needs_context"] else '<span class="tag">diff\'te görünür</span>'
        rows.append(
            f'<tr><td class="bug"><code>{e(b["file"])}:{b["line"]}</code> {kind}'
            f'<div class="note">{e(b["note"])}</div></td>{_cell(_match_for(b, no))}{_cell(_match_for(b, yes))}</tr>'
        )

    def fps(mode):
        items = "".join(f'<li><code>{e(f["file"])}:{f["line"]}</code> {e(f["title"])}</li>' for f in mode["false_alarms"])
        return f"<ul>{items}</ul>" if items else "<p>yok</p>"

    ctx_items = "".join(
        f'<details><summary><code>{e(i["file"])}:{i["start"]}-{i["end"]}</code> <b>{e(i["name"])}</b> — {e(i["reason"])}'
        f'{" (" + e(i["detail"]) + ")" if i["detail"] else ""}</summary><pre>{e(i["code"])}</pre></details>'
        for i in d["context"]["items"]
    )

    def stat(label, mode, ctx_note=True):
        dn, dt = counts(mode, False)
        cn, ct = counts(mode, True)
        return (f'<div class="stat"><h3>{label}</h3><p class="big">{dn + cn}/{dt + ct}</p>'
                f'<p>diff\'te görünen: {dn}/{dt} · bağlam gerektiren: <b>{cn}/{ct}</b></p>'
                f'<p>yanlış alarm: {len(mode["false_alarms"])} · süre: {mode["seconds"]} sn</p></div>')

    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>RAG Karşılaştırma</title>
<style>
:root {{ --ink:#1b1f24; --muted:#5b6470; --line:#dde2e8; --soft:#f4f6f9; --ok:#e7f5ec; --okt:#1f7a45; --no:#fbecec; --not:#a33; --acc:#1f5fbf; }}
body {{ font-family: "Segoe UI", Arial, sans-serif; color: var(--ink); background:#fff; margin: 24px auto; max-width: 1200px; padding: 0 16px; font-size: 14px; }}
h1 {{ margin: 0 0 4px; }} .sub {{ color: var(--muted); margin-bottom: 16px; }}
.stats {{ display:grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 12px 0 20px; }}
.stat {{ border:1px solid var(--line); border-radius:8px; padding:12px 16px; }} .stat h3 {{ margin:0; }}
.big {{ font-size: 28px; font-weight: 700; margin: 4px 0; color: var(--acc); }} .stat p {{ margin: 2px 0; }}
table {{ width:100%; border-collapse: collapse; }} th, td {{ border-bottom:1px solid var(--line); padding:8px; vertical-align: top; text-align:left; }}
th {{ background: var(--soft); }} td.bug {{ width: 34%; }} .note {{ color: var(--muted); margin-top: 4px; }}
td.hit {{ background: var(--ok); color: var(--okt); }} td.miss {{ background: var(--no); color: var(--not); }}
.expl {{ color: var(--ink); margin-top: 4px; }} .tag {{ font-size: 11px; padding: 1px 6px; border-radius: 8px; background:#e9ecf1; }}
.tag.ctx {{ background:#fff1d6; }} code {{ font-family: Consolas, monospace; font-size: 12.5px; }}
pre {{ background: var(--soft); padding: 8px; overflow-x: auto; font-size: 12.5px; }} details {{ margin: 6px 0; }}
.cols {{ display:grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
@media (max-width: 760px) {{ .stats, .cols {{ grid-template-columns: 1fr; }} }}
</style></head><body>
<h1>RAG'sız ve RAG'lı inceleme</h1>
<div class="sub">{e(d["description"])} · Model: <b>{e(d["model"])}</b> · Bağlam: {len(d["context"]["items"])} parça, ~{d["context"]["tokens"]} token (bütçe {d["budget"]})</div>
<div class="stats">{stat("RAG'sız (sadece diff)", no)}{stat("RAG'lı (diff + depo bağlamı)", yes)}</div>
<table><tr><th>PR'daki hata</th><th>RAG'sız</th><th>RAG'lı</th></tr>{"".join(rows)}</table>
<h2>Yanlış alarmlar</h2><div class="cols"><div><h3>RAG'sız</h3>{fps(no)}</div><div><h3>RAG'lı</h3>{fps(yes)}</div></div>
<h2>RAG'ın getirdiği bağlam</h2><p class="sub">Modele diff'ten önce verilen depo kodu. Getirme {d["context"]["seconds"]} sn sürdü.</p>{ctx_items}
</body></html>"""


if __name__ == "__main__":
    asyncio.run(main())
