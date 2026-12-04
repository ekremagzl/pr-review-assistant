"""RAG vakalarını model çalıştırmadan kontrol eder ve pr.diff dosyalarını yazar.

Kontroller: her işaret diff'te eklenen bir satırda; case.json'daki notlar işaretlerle birebir aynı;
aynı dosyada aynı kategorideki iki hata en az 4 satır arayla (±3 eşleştirmede karışmasın).
Kullanım: python eval/rag_cases/check_cases.py [vaka ...]   (boşsa bütün vakalar)
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
sys.path.insert(0, str(HERE.parent))
sys.stdout.reconfigure(encoding="utf-8")

from build_testset import added_line_numbers  # noqa: E402
from compare_rag import load_case  # noqa: E402

# İlk iki demo ölçüldükten sonra değiştirilmez; yakınlık uyarıları bilgi olarak yazılır.
FROZEN = {"01_shop_admin", "02_hotel_booking"}


def check(folder: Path) -> list[str]:
    problems = []
    info = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    base, head, diff, bugs, _ = load_case(folder)
    (folder / "pr.diff").write_text(diff, encoding="utf-8", newline="\n")
    per_file = {}
    for chunk in diff.split("diff --git ")[1:]:
        path = chunk.split(" b/", 1)[1].split("\n", 1)[0]
        per_file[path] = added_line_numbers("diff --git " + chunk)
    keys = {f"{b['file']}:{b['line']}" for b in bugs}
    for b in bugs:
        if b["line"] not in per_file.get(b["file"], set()):
            problems.append(f"{b['file']}:{b['line']} diff'te eklenen satır değil")
    for k in keys - set(info["notes"]):
        problems.append(f"{k} işaretli ama notu yok")
    for k in set(info["notes"]) - keys:
        problems.append(f"{k} notu var ama işaret yok")
    for a in bugs:
        for b in bugs:
            if a is not b and a["file"] == b["file"] and 0 < b["line"] - a["line"] <= 3 \
                    and set(a["categories"]) & set(b["categories"]):
                problems.append(f"{a['file']}:{a['line']} ve {b['line']} aynı kategoride ve 3 satırdan yakın")
    ctx = sum(b["needs_context"] for b in bugs)
    print(f"{folder.name}: {len(bugs)} hata ({ctx} bağlam, {len(bugs) - ctx} doğrudan), base {len(base)} dosya, "
          f"PR {len(head)} dosya, diff {len(diff.splitlines())} satır" + ("" if not problems else "  (uyarı var)"))
    return problems


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(p.name for p in HERE.iterdir() if (p / "case.json").exists())
    problems, notes = [], []
    for n in names:
        (notes if n in FROZEN else problems).extend(f"{n}: {p}" for p in check(HERE / n))
    if notes:
        print("Bilgi (eski vakalar, değiştirilmez):\n  " + "\n  ".join(notes))
    print("\n".join(problems) or "Yeni vakalarda sorun yok")
    sys.exit(1 if problems else 0)
