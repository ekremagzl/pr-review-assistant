"""Bölüm 3 kayıtlarının depo arşivlerini indirir (codeload.github.com, kaydın commit'i). Arşivler diske açılmaz,
içlerindeki hiçbir kod çalıştırılmaz. Yer: training/data_v5_raw/repos/ (real_data.load_files oradan okur).
Toplam 300 MB'ı aşarsa durur. Tekrar çalıştırılırsa inenleri atlar.

Kullanım: python -I eval/real_cases/fetch_repos.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import httpx

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "training" / "data_v5_raw" / "repos"
LIMIT = 300e6
rows = [json.loads(x) for x in open(HERE / "sample.jsonl", encoding="utf-8")]

new, failed = 0, []
for repo, commit in sorted({(r["repo"], r["commit"]) for r in rows}):
    f = OUT / f"{repo.replace('/', '__')}.{commit[:8]}.tar.gz"
    if f.exists():
        continue
    p = subprocess.run(["gh", "api", f"repos/{repo}/commits/{commit}", "--jq", ".sha"], capture_output=True, text=True)
    sha = p.stdout.strip()
    if p.returncode or not re.fullmatch(r"[0-9a-f]{40}", sha) or sha != commit:
        failed.append((repo, "commit bulunamadı"))
        continue
    tmp, n = f.with_suffix(".part"), 0
    try:
        with httpx.stream("GET", f"https://codeload.github.com/{repo}/tar.gz/{sha}", timeout=180,
                          follow_redirects=True) as r:
            r.raise_for_status()
            with open(tmp, "wb") as w:
                for c in r.iter_bytes():
                    n += len(c)
                    if new + n > LIMIT:
                        raise SystemExit(f"300 MB sınırı aşıldı ({repo}), durduruldu")
                    w.write(c)
        tmp.rename(f)
        new += n
        print(f"{repo}: {n / 1e6:.1f} MB", flush=True)
    except httpx.HTTPError as x:
        failed.append((repo, repr(x)[:80]))
    finally:
        tmp.unlink(missing_ok=True)
print(f"yeni indirilen {new / 1e6:.0f} MB | başarısız: {failed}")
