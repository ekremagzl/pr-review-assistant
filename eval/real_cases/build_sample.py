"""Bölüm 3 için elle seçilen gerçek hata kayıtlarını `sample.jsonl`'a yazar (pilot_sample.jsonl ile aynı biçim).
Yalnızca yerel parquet ve pilot dosyasını okur. Seçim gerekçeleri README.md'de.

Kullanım: python -I eval/real_cases/build_sample.py
"""
import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "training" / "data_v5_raw"
OUT = Path(__file__).resolve().parent / "sample.jsonl"
sys.stdout.reconfigure(encoding="utf-8")

# candidates.txt'den (tohum 44) koddan görülebilir diye seçilenler
NEW = [
    "PennyLaneAI__pennylane-3182", "asottile__pyupgrade-332", "beetbox__beets-3982", "canonical__operator-1000",
    "eonu__sequentia-251", "gawel__pyquery-221", "google__mobly-328", "googleapis__google-resumable-media-python-450",
    "john-kurkowski__tldextract-258", "mie-lab__trackintel-516", "mrf345__flask_minify-12",
    "pre-commit__pre-commit-hooks-944", "tophat__syrupy-607", "pydicom__pydicom-811",
]
# pilot örneğinden koddan görülebilir 4 kayıt (arşivleri zaten var)
PILOT = ["icetemple__genrss-11", "googleapis__python-datastore-115", "slackapi__python-slack-events-api-76",
         "typesafehub__conductr-cli-538"]

pilot = {r["instance_id"]: r for r in map(json.loads, open(RAW / "pilot_sample.jsonl", encoding="utf-8"))}
table = pq.read_table(RAW / "swe-rebench" / "filtered-00000-of-00001.parquet",
                      columns=["instance_id", "repo", "base_commit", "patch", "problem_statement", "license_name"])
rows = {r["instance_id"]: r for r in table.to_pylist() if r["instance_id"] in NEW}

out = []
for i in NEW:
    r = rows[i]
    out.append({"source": "rebench", "repo": r["repo"], "commit": r["base_commit"], "instance_id": i, "patch": r["patch"],
                "problem_statement": r["problem_statement"], "license": r["license_name"]})
missing = [i for i in PILOT if i not in pilot]
if missing:
    raise SystemExit(f"pilotta yok: {missing}")
out += [pilot[i] for i in PILOT]
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(f"{len(out)} kayıt -> {OUT.name}")
