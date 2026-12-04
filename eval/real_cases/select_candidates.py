"""Bölüm 3 (gerçek hatalar) için SWE-rebench'ten aday seçer. Yalnızca yerel parquet dosyasını okur; hiçbir şey indirmez,
hiçbir kod çalıştırmaz. Seçim içeriğe bakılmadan süzgeç + tohumla yapılır; adaylar sonra elle "koddan görülebilir mi"
diye okunur (ölçütler README'de).

Kullanım: python eval/real_cases/select_candidates.py > eval/real_cases/candidates.txt
"""
import json
import random
import re
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "training" / "data_v5_raw"
sys.stdout.reconfigure(encoding="utf-8")
import io, contextlib  # noqa: E401,E402

with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")):
    g = runpy.run_path(str(RAW / "pilot_stats.py"))
rows, norm, patch_info = g["a"], g["norm"], g["patch_info"]

pilot = [json.loads(x) for x in open(RAW / "pilot_sample.jsonl", encoding="utf-8")]
used_ids = {r["instance_id"] for r in pilot}
used_repos = {norm(r["repo"]) for r in pilot} | {"pudo/dataset", "oauthlib/oauthlib", "dandi/dandi-cli", "flyingcircusio/batou"}
BUGGY = re.compile(r"\b(error|exception|crash|wrong|incorrect|bug|fails?|failing|traceback|broken|returns? none|not work)", re.I)
FEATURE = re.compile(r"feature request|support for|add (an )?option|would be nice|enhancement|proposal|deprecat", re.I)


def source_hunks(patch):
    parts = re.split(r"(?m)^(?=diff --git )", patch)
    src = patch_info(patch)[0]
    return [p for p in parts if any(p.startswith(f"diff --git a/{f} ") for f in src)]


def changed(hunks):
    rem = [l[1:] for h in hunks for l in h.splitlines() if l.startswith("-") and not l.startswith("---")]
    add = [l[1:] for h in hunks for l in h.splitlines() if l.startswith("+") and not l.startswith("+++")]
    return rem, add


cands = []
for r in rows:
    repo = norm(r["repo"])
    if r["instance_id"] in used_ids or repo in used_repos:
        continue
    hunks = source_hunks(r["patch"])
    rem, add = changed(hunks)
    if len(hunks) != 1 or not rem or len(rem) + len(add) > 8:
        continue
    text = r["problem_statement"]
    if not BUGGY.search(text) or FEATURE.search(text):
        continue
    cands.append((repo, r, rem, add))

rng = random.Random(44)
rng.shuffle(cands)
seen = set()
n = 0
for repo, r, rem, add in cands:
    if repo in seen:
        continue
    seen.add(repo)
    n += 1
    title = " ".join(r["problem_statement"].split())[:160]
    print(f"### {n}. {r['instance_id']}  ({repo}, {r.get('license_name')})\n    {title}")
    for x in rem:
        print("    - " + x.strip()[:110])
    for x in add:
        print("    + " + x.strip()[:110])
    if n == 70:
        break
print(f"\n(toplam uygun aday: {len(cands)}, farklı repo: {len({c[0] for c in cands})})", file=sys.stderr)
