"""Pilot kayıtlarını elle incelemek için tek dosyalık HTML sayfası üretir (docs/v5-veri-plani.md, 8. bölüm).

Her kartta: issue metni, PR diff'i (etiketli satır işaretli), düzeltmedeki karşılığı ve getirilen bağlam.
Kararlar tarayıcıda saklanır; "Kararları indir" ile pilot_kararlar.json alınır.

Kullanım: .venv/Scripts/python.exe training/pilot_review.py   -> training/data_v5_raw/pilot_inceleme.html
"""

import html
import json
import re
import sys
from pathlib import Path

RAW = Path(__file__).resolve().parent / "data_v5_raw"
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
VERDICTS = [
    ("dogru", "Doğru: gerçek hata, satır doğru"),
    ("satir", "Hata gerçek, satır yanlış"),
    ("degil", "Hata değil (yeni özellik, stil, davranış tercihi)"),
    ("bulunamaz", "Hata gerçek ama PR'a ve bağlama bakarak anlaşılamaz"),
    ("emin", "Emin değilim"),
]
CSS = """
:root{--bg:#f7f7f5;--card:#fff;--fg:#1d1f21;--muted:#62666b;--line:#dcdcd8;--bug:#ffe1dc;--bugfg:#8f1d10;--ok:#dff3e2;--code:#f1f1ee;--accent:#1f5fa8}
@media (prefers-color-scheme:dark){:root{--bg:#17191b;--card:#212427;--fg:#e8e8e6;--muted:#a0a5aa;--line:#383c40;--bug:#54251f;--bugfg:#ffc4ba;--ok:#203f28;--code:#1b1d20;--accent:#7fb4f0}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}
main{max-width:1000px;margin:auto;padding:16px}header.bar{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;z-index:1;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
button{font:inherit;padding:6px 14px;border:1px solid var(--accent);background:none;color:var(--accent);border-radius:6px;cursor:pointer}
article{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px;margin:20px 0}article.done{border-color:var(--accent)}
h2{font-size:18px;margin:0 0 4px}h3{font-size:15px;margin:16px 0 6px}.muted{color:var(--muted);font-size:14px}
pre{background:var(--code);padding:10px;overflow:auto;max-height:440px;font:13px/1.45 ui-monospace,Consolas,monospace;margin:0;border-radius:6px}
pre.issue{white-space:pre-wrap;max-height:240px}pre span{display:block}pre .bug{background:var(--bug);color:var(--bugfg);font-weight:600}pre .fix{background:var(--ok)}
fieldset{border:1px solid var(--line);border-radius:6px;margin:16px 0 0;padding:10px 14px}label{display:block;padding:3px 0}textarea{width:100%;font:inherit;background:var(--code);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:6px}
"""
JS = """
const KEY='v5-pilot-kararlar';let data={};try{data=JSON.parse(localStorage.getItem(KEY))||{}}catch(e){}
const cards=[...document.querySelectorAll('article')];
function count(){const v=cards.map(c=>(data[c.dataset.id]||{}).karar).filter(Boolean);
 cards.forEach(c=>c.classList.toggle('done',!!(data[c.dataset.id]||{}).karar));
 document.getElementById('sayac').textContent=`${v.length}/${cards.length} incelendi, ${v.filter(x=>x==='dogru').length} doğru`}
function save(id,k,v){data[id]={...(data[id]||{}),[k]:v};try{localStorage.setItem(KEY,JSON.stringify(data))}catch(e){}count()}
cards.forEach(c=>{const id=c.dataset.id,d=data[id]||{};
 c.querySelectorAll('input').forEach(i=>{i.checked=d.karar===i.value;i.onchange=()=>save(id,'karar',i.value)});
 const t=c.querySelector('textarea');t.value=d.not||'';t.oninput=()=>save(id,'not',t.value)});
document.getElementById('indir').onclick=()=>{const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,1)],{type:'application/json'}));a.download='pilot_kararlar.json';a.click()};count();
"""


def diff_html(diff: str, marks: set[tuple[str, int]]) -> str:
    out, path, n = [], None, None
    for ln in diff.splitlines():
        m = HUNK.match(ln)
        if ln.startswith("+++ b/"):
            path = ln[6:]
        if m:
            n = int(m[1])
            out.append(f"<span>{html.escape(ln)}</span>")
        elif ln.startswith("diff --git") or n is None:
            n = None
            out.append(f"<span>{html.escape(ln)}</span>")
        elif ln.startswith("-"):
            out.append(f"<span>      {html.escape(ln)}</span>")
        else:
            cls = ' class="bug"' if (path, n) in marks else ""
            out.append(f"<span{cls}>{n:>5} {html.escape(ln)}</span>")
            n += 1
    return "".join(out)


def card(i: int, r: dict) -> str:
    e = html.escape
    marks = {(lb["file"], lb["line"]) for lb in r["labels"]}
    fixes = ""
    for lb in r["labels"]:
        what = "değişen satır" if lb["kind"] == "changed" else "eksik kod (etiket, eksiğin hemen sonrasındaki satırda)"
        body = "".join(f'<span class="bug">- {e(x)}</span>' for x in lb["buggy"]) + \
            "".join(f'<span class="fix">+ {e(x)}</span>' for x in lb["clean"])
        fixes += f'<p class="muted">{e(lb["file"])}:{lb["line"]} · {e(lb["function"])} · {what}</p><pre>{body}</pre>'
    ctx = "".join(f"<li><code>{e(c['file'])} {e(c['name'])}</code> — {e(c['reason'])}</li>" for c in r["context"])
    names = f"{len(r['fix_names_retrieved'])}/{len(r['fix_names'])}" if r["fix_names"] else "yok"
    prompt_ctx = r["prompt"].split("\n## Diff\n")[0]
    radios = "".join(f'<label><input type="radio" name="k{i}" value="{v}"> {e(t)}</label>' for v, t in VERDICTS)
    return f"""<article data-id="{e(r['instance_id'])}">
<h2>{i}. {e(r['repo'])}</h2>
<p class="muted">{e(r['source'])} · {e(r['instance_id'])} · düzeltmede geçen ve repoda tanımlı isimlerden getirilen: {names}</p>
<h3>Sorun açıklaması (model görmez)</h3><pre class="issue">{e(r['problem_statement'][:3000])}</pre>
<h3>PR (modelin gördüğü diff, etiketli satır kırmızı)</h3><pre>{diff_html(r['diff'], marks)}</pre>
<h3>Düzeltme (model görmez)</h3>{fixes}
<details><summary>Getirilen bağlam: {len(r['context'])} parça</summary><ul>{ctx}</ul><pre>{e(prompt_ctx)}</pre></details>
<fieldset><legend>Karar</legend>{radios}<textarea rows="2" aria-label="Not" placeholder="Not (isteğe bağlı)"></textarea></fieldset>
</article>"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = [json.loads(x) for x in open(RAW / "pilot_examples.jsonl", encoding="utf-8")]
    page = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>v5 pilot inceleme</title><style>{CSS}</style></head><body>
<header class="bar"><strong>v5 pilot inceleme</strong><span id="sayac"></span><button id="indir">Kararları indir</button></header>
<main>{''.join(card(i, r) for i, r in enumerate(rows, 1))}</main><script>{JS}</script></body></html>"""
    out = RAW / "pilot_inceleme.html"
    out.write_text(page, encoding="utf-8")
    print(f"{len(rows)} kayıt -> {out}")


if __name__ == "__main__":
    main()
