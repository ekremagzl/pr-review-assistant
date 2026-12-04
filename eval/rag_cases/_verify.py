"""Vaka doğrulama yardımcısı: base'in üstüne head'i koyup geçici bir klasörde import edilebilir hale getirir.

Her vakanın verify.py dosyası bunu kullanır. İşaretler (# BUG(...)) yorum olduğu için kod olduğu gibi çalışır.
Bu dosyalar indekslenmez ve modele gösterilmez (yalnızca base/ ve head/ kullanılır).
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path


def workspace(case_dir: Path, env: dict | None = None) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="ragcase_"))
    shutil.copytree(case_dir / "base", tmp, dirs_exist_ok=True)
    shutil.copytree(case_dir / "head", tmp, dirs_exist_ok=True)
    os.environ.update(env or {})
    sys.path.insert(0, str(tmp))
    return tmp


class Request:
    def __init__(self, user=None, json=None, args=None, session=None, cookies=None, body=b"", headers=None):
        self.user, self.json, self.args = user or {}, json or {}, args or {}
        self.session, self.cookies, self.body, self.headers = session or {}, cookies or {}, body, headers or {}


sys.stdout.reconfigure(encoding="utf-8")
RESULTS = []


def check(label: str, ok: bool, detail: str = ""):
    ok = bool(ok)
    RESULTS.append(ok)
    print(("DOĞRULANDI " if ok else "DOĞRULANAMADI ") + label + (f"  ({detail})" if detail else ""))


def done():
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} hata doğrulandı")
    sys.exit(0 if all(RESULTS) else 1)
