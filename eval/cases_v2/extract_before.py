"""Bölüm 1 PR'larının before.py dosyalarını depo arşivlerinden METİN olarak çıkarır.

Arşivler v5 pilotunda indirildi (training/data_v5_raw/repos, git'te yok). Arşiv diske açılmaz, içindeki hiçbir kod
çalıştırılmaz ya da kurulmaz; yalnızca manifest'teki dosyanın metni okunur. before.py zaten varsa dokunulmaz.
Kullanım: python -I eval/cases_v2/extract_before.py
"""
import json
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOS = HERE.parent.parent / "training" / "data_v5_raw" / "repos"
sys.stdout.reconfigure(encoding="utf-8")

manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
for case_id, info in manifest.items():
    target = HERE / case_id / "before.py"
    if target.exists():
        continue
    archive = REPOS / f"{info['repo'].replace('/', '__')}.{info['commit'][:8]}.tar.gz"
    with tarfile.open(archive) as tar:
        member = next(m for m in tar if m.isfile() and m.name.split("/", 1)[-1] == info["path"])
        text = tar.extractfile(member).read().decode("utf-8").replace("\r\n", "\n")
    target.parent.mkdir(exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"{case_id}: {info['repo']}/{info['path']} ({text.count(chr(10))} satır)")
