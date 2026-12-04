"""Bölüm 3 PR'larındaki kodun geldiği depoların lisans metinlerini THIRD_PARTY_LICENSES.md'ye yazar.
Lisans dosyası arşivden yalnızca metin olarak okunur.

Kullanım: python -I eval/real_cases/write_licenses.py
"""
import json
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOS = HERE.parent.parent / "training" / "data_v5_raw" / "repos"
sys.stdout.reconfigure(encoding="utf-8")

cases = json.loads((HERE / "testset_real.json").read_text(encoding="utf-8"))["cases"]
parts = ["# Üçüncü taraf lisansları\n",
         "`pr.diff` dosyalarındaki kod aşağıdaki açık kaynak depolardan, düzeltilmeden önceki (hatalı) halleriyle alındı.",
         "Hatalar özgün projelerde gerçekten vardı ve sonradan düzeltildi. Lisans metinleri depolardan olduğu gibi alındı.\n"]
missing = []
for c in sorted(cases, key=lambda c: c["repo"].lower()):
    with tarfile.open(REPOS / f"{c['repo'].replace('/', '__')}.{c['commit'][:8]}.tar.gz") as t:
        lic = sorted((m for m in t if m.isfile() and re.fullmatch(r"[^/]+/(licen[sc]e|copying)(\.\w+)?", m.name, re.I)),
                     key=lambda m: len(m.name))
        text = t.extractfile(lic[0]).read().decode("utf-8", "replace").replace("\r\n", "\n").strip() if lic else None
    if text is None:
        missing.append(c["repo"])
    parts.append(f"## {c['repo']} (commit {c['commit'][:12]})\n")
    parts.append(f"Kullanıldığı PR: {c['case']}. Lisans (veri setindeki etiket): {c['license']}\n")
    parts.append(f"```text\n{text}\n```\n" if text else "Depoda lisans dosyası bulunamadı; lisans veri setindeki etikete göre yazıldı.\n")
(HERE / "THIRD_PARTY_LICENSES.md").write_text("\n".join(parts), encoding="utf-8", newline="\n")
print(f"{len(cases)} depo, lisans dosyası olmayan: {missing}")
