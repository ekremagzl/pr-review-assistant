"""v4 eğitim verisi: RAG bağlamlı örnekler + v2 biçiminde bağlamsız örnekler.

Neden: C2 (v2) bağlamsız promptla eğitildi. RAG'ın getirdiği depo kodunu görmezden geliyor
(eval/rag_cases/01_shop_admin: RAG'sız da RAG'lı da 1/7). v4, aynı modele bağlamı kullanmayı öğretir.

Her bağlamlı örnek için küçük, çok dosyalı bir repo üretilir:
  - yardımcı modüller (context_templates.py: hatanın anlaşılması için gereken kod)
  - ilgisiz modüller: gerçek açık kaynak fonksiyonlar ve kullanılmayan başka yardımcılar (getirmedeki gürültü)
  - PR'da değişen dosya: bağlam hatalı/doğru çağıranlar + bug_templates.py'den doğrudan hatalar
Repo, botun kullandığı kodla indekslenir ve sorgulanır (app.rag: tree-sitter + nomic-embed-text + retrieve).
Prompt botla birebir aynıdır: build_review_prompt(diff, bağlam). Yani model eğitimde, çalışırken göreceği
bağlamın aynısını görür; getirmenin kaçırdığı ve getirdiği gürültü dahil.

Getirme gerekli kodu bulamazsa o bağlam hatasının etiketi kaldırılır: kanıt yoksa model bulgu yazmamalı.

Karışım: örneklerin --plain oranı v2 biçiminde bağlamsız (bot RAG kapalıyken de iyi çalışsın).

Kullanım (proje klasöründen; Ollama'da nomic-embed-text gerekli):
    .venv/Scripts/python.exe training/generate_rag_dataset.py --n 3000 --out training/data_v4
"""

import argparse
import json
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "eval"))

import generate_dataset as gd  # noqa: E402
from bug_templates import NOUNS, SLOT_POOLS, TEMPLATES  # noqa: E402
from build_testset import make_diff  # noqa: E402
from context_templates import BUG_MARK, CONTEXT_TEMPLATES, PACKAGES, ContextTemplate  # noqa: E402

from app.rag.embedder import OllamaEmbedder  # noqa: E402
from app.rag.indexer import index_files  # noqa: E402
from app.rag.retriever import retrieve  # noqa: E402
from app.rag.store import MemoryStore  # noqa: E402
from app.review import CATEGORY_LABELS, SYSTEM_PROMPT, Category, ReviewResult, build_review_prompt  # noqa: E402

MAX_CHARS = 15000      # ~4700 token; notebook'ta MAX_SEQ_LENGTH 6144
TOKEN_BUDGET = 2000    # botun varsayılanı (RAG_TOKEN_BUDGET)
SUBDIRS = ["routes", "services", "handlers", "api", "jobs", "views"]
SUFFIXES = ["service", "handlers", "routes", "views", "jobs", "api"]


# ------------------------------------------------------------------------------------- şablon doldurma
def fill_ctx(t: ContextTemplate, buggy: bool, fn_name: str, pkg: str, rng: random.Random) -> dict:
    fields = [t.title, t.explanation, t.suggestion, t.helper_path, t.helper, t.buggy, t.clean, t.siblings,
              *t.imports, *(t.clean_imports or ()), *t.siblings_imports, *t.needs]
    names = set(re.findall(r"\$(\w+)", "\n".join(fields))) - {"fn", "pkg", "hmod"}
    values = {"fn": fn_name, "pkg": pkg}
    used = {fn_name}
    for name in sorted(names):
        pool = t.slots.get(name) or SLOT_POOLS.get(name) or [name]
        choices = [v for v in pool if v not in used] or pool
        values[name] = rng.choice(choices)
        used.add(values[name])
    sub = lambda s: Template(s).safe_substitute(values)  # noqa: E731
    values["hmod"] = sub(t.helper_path)

    code = sub(t.buggy if buggy else t.clean)
    lines = code.rstrip("\n").splitlines()
    bug_index = None
    for i, line in enumerate(lines):
        if BUG_MARK in line:
            bug_index = i if buggy else None
            lines[i] = line.replace("  " + BUG_MARK, "").replace(BUG_MARK, "").rstrip()
    imports = t.imports if buggy or t.clean_imports is None else t.clean_imports
    return {
        "helper_path": values["hmod"],
        "helper": sub(t.helper),
        "lines": lines,
        "bug_index": bug_index,
        "imports": [sub(i) for i in imports],
        "siblings": sub(t.siblings).rstrip("\n").splitlines() if t.siblings else [],
        "siblings_imports": [sub(i) for i in t.siblings_imports],
        "needs": {sub(n) for n in t.needs},
        "texts": {k: sub(getattr(t, k)) for k in ("title", "explanation", "suggestion")},
        "template": t,
    }


def module_from_reals(rng: random.Random, reals: list[str], k: int) -> str:
    return "\n\n".join(f.rstrip("\n") for f in rng.sample(reals, k)) + "\n"


# ------------------------------------------------------------------------------------- örnek kurma
def build_context_example(i: int, rng: random.Random, reals: list[str], embedder) -> tuple[dict, dict]:
    pkg = rng.choice(PACKAGES)
    all_clean = rng.random() < 0.20
    ctx_ts = rng.sample(CONTEXT_TEMPLATES, rng.choice([1, 1, 2, 2, 2, 3]))
    direct_ts = rng.sample(TEMPLATES, rng.choice([0, 0, 1, 1, 2]))
    used: set[str] = set()

    ctx_blocks = [fill_ctx(t, (not all_clean) and rng.random() < 0.65, gd.random_fn_name(rng, used), pkg, rng)
                  for t in ctx_ts]
    direct_blocks = []
    for t in direct_ts:
        buggy = (not all_clean) and rng.random() < 0.80
        lines, bug_idx, texts = gd.fill(t, buggy, gd.random_fn_name(rng, used), rng)
        direct_blocks.append({"lines": lines, "bug_index": bug_idx if buggy else None, "texts": texts,
                              "template": t, "imports": list(t.imports)})

    path = f"{pkg}/{rng.choice(SUBDIRS)}/{rng.choice(NOUNS)}_{rng.choice(SUFFIXES)}.py"
    has_siblings = any(b["siblings"] for b in ctx_blocks)
    mode = "modify" if has_siblings or rng.random() < 0.5 else "new"

    # --- base repo
    base: dict[str, str] = {f"{pkg}/__init__.py": ""}
    for b in ctx_blocks:
        base[b["helper_path"]] = b["helper"]
    decoys = [t for t in CONTEXT_TEMPLATES if t not in ctx_ts]
    for t in rng.sample(decoys, rng.choice([0, 1, 2])):  # kullanılmayan yardımcılar: ilgisiz bağlam
        d = fill_ctx(t, False, gd.random_fn_name(rng, used), pkg, rng)
        base.setdefault(d["helper_path"], d["helper"])
    for _ in range(rng.choice([1, 2, 3])):
        base.setdefault(f"{pkg}/{rng.choice(NOUNS)}_utils.py", module_from_reals(rng, reals, rng.choice([2, 3, 4])))

    before_lines: list[str] | None = None
    if mode == "modify":
        old_imports = sorted({imp for b in ctx_blocks for imp in b["siblings_imports"]})
        body: list[str] = []
        for b in ctx_blocks:
            if b["siblings"]:
                body += b["siblings"] + ["", ""]
        for f in rng.sample(reals, rng.choice([1, 2])):
            body += f.rstrip("\n").splitlines() + ["", ""]
        before_lines = (old_imports + ["", ""] if old_imports else []) + body
        while before_lines and before_lines[-1] == "":
            before_lines.pop()
        base[path] = "\n".join(before_lines) + "\n"

    # --- head: yeni import'lar en üste, yeni fonksiyonlar sona
    new_imports = sorted({imp for b in ctx_blocks + direct_blocks for imp in b["imports"]})
    blocks = ctx_blocks + direct_blocks
    rng.shuffle(blocks)
    head: list[str] = []
    if mode == "modify":
        old = list(before_lines)
        n_old_imports = 0
        while n_old_imports < len(old) and old[n_old_imports].startswith(("import ", "from ")):
            n_old_imports += 1
        head = old[:n_old_imports] + [i for i in new_imports if i not in old] + old[n_old_imports:]
        if not n_old_imports and new_imports:
            head = [i for i in new_imports] + ["", ""] + old
        head += ["", ""]
    else:
        head = new_imports + (["", ""] if new_imports else [])
    positions = []
    for b in blocks:
        start = len(head)
        head += b["lines"] + ["", ""]
        if b["bug_index"] is not None:
            positions.append((start + b["bug_index"] + 1, b))
    while head and head[-1] == "":
        head.pop()
    head_src = "\n".join(head) + "\n"

    diff = make_diff(path, before_lines, head)

    # --- getirme: botun kodu
    store = MemoryStore()
    repo, commit = f"synthetic/{pkg}", f"ex{i}"
    index_files(store, embedder, repo, commit, base)
    ctx = retrieve(diff, {path: head_src}, store, embedder, repo, commit, TOKEN_BUDGET)
    got = {it.chunk.short_name for it in ctx.items} | {it.chunk.name for it in ctx.items}

    findings, dropped = [], 0
    for line, b in sorted(positions, key=lambda p: p[0]):
        is_ctx = isinstance(b["template"], ContextTemplate)
        if is_ctx and not (b["needs"] & got):
            dropped += 1  # gerekli kod bağlamda yok: model bunu bilemez, etiketlenmez
            continue
        t = b["template"]
        findings.append({"file": path, "line": line, "category": t.category, "severity": t.severity, **b["texts"]})

    if findings:
        cats = sorted({CATEGORY_LABELS[Category(f["category"])] for f in findings})
        summary = f"Bu PR'da {len(findings)} sorun bulundu ({', '.join(cats).lower()})."
    else:
        summary = "Değişikliklerde bir sorun bulunmadı."
    answer = ReviewResult.model_validate({"summary": summary, "findings": findings})
    context_text = ctx.render() or None
    ex = {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_review_prompt(diff, context_text)},
            {"role": "assistant", "content": answer.model_dump_json()},
        ],
        "meta": {
            "kind": "rag", "mode": mode, "path": path,
            "templates": [b["template"].key + ("*" if b["bug_index"] is not None else "") for b in blocks],
            "bugs": [f["line"] for f in findings], "dropped": dropped,
            "context_items": len(ctx.items), "context_tokens": ctx.tokens,
        },
    }
    return ex, {"dropped": dropped}


def build_plain_example(rng: random.Random, reals: list[str]) -> dict:
    ex = gd.build_example(rng, reals)
    ex["meta"]["kind"] = "plain"
    return ex


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=3000)
    p.add_argument("--plain", type=float, default=0.4, help="bağlamsız (v2 biçimi) örneklerin oranı")
    p.add_argument("--val", type=float, default=0.05)
    p.add_argument("--seed", type=int, default=44)
    p.add_argument("--out", default=str(ROOT / "training" / "data_v4"))
    p.add_argument("--embed-url", default="http://localhost:11434")
    p.add_argument("--embed-model", default="nomic-embed-text")
    args = p.parse_args()

    gd.SIZE_CHOICES = [1, 2, 3]  # bağlamsız kısım v2 ile aynı dağılım (v3'ün 1-9'u ezberi artırmıştı)
    rng = random.Random(args.seed)
    reals = gd.collect_real_functions()
    embedder = OllamaEmbedder(args.embed_url, args.embed_model)
    n_plain = int(args.n * args.plain)
    kinds = ["plain"] * n_plain + ["rag"] * (args.n - n_plain)
    rng.shuffle(kinds)

    examples, too_long, dropped, started = [], 0, 0, time.perf_counter()
    for i, kind in enumerate(kinds):
        while True:
            if kind == "plain":
                ex, info = build_plain_example(rng, reals), {"dropped": 0}
            else:
                ex, info = build_context_example(i, rng, reals, embedder)
            if sum(len(m["content"]) for m in ex["messages"]) <= MAX_CHARS:
                break
            too_long += 1
        dropped += info["dropped"]
        examples.append(ex)
        if (i + 1) % 100 == 0:
            el = time.perf_counter() - started
            print(f"{i + 1}/{args.n} örnek, {el / 60:.1f} dk (kalan ~{el / (i + 1) * (args.n - i - 1) / 60:.0f} dk)", flush=True)

    n_val = max(1, int(len(examples) * args.val))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, part in (("train.jsonl", examples[n_val:]), ("val.jsonl", examples[:n_val])):
        with open(out / name, "w", encoding="utf-8") as f:
            for ex in part:
                f.write(json.dumps(ex, ensure_ascii=False) + "\n")

    rag = [e for e in examples if e["meta"]["kind"] == "rag"]
    chars = [sum(len(m["content"]) for m in e["messages"]) for e in examples]
    ctx_bugs = Counter(t.rstrip("*") for e in rag for t in e["meta"]["templates"] if t.endswith("*") and t.startswith("ctx_"))
    stats = {
        "examples": len(examples), "train": len(examples) - n_val, "val": n_val,
        "plain": len(examples) - len(rag), "rag": len(rag),
        "clean_examples": sum(1 for e in examples if not e["meta"]["bugs"]),
        "too_long_skipped": too_long, "ctx_labels_dropped_no_context": dropped,
        "avg_chars": round(sum(chars) / len(chars)), "max_chars": max(chars),
        "avg_context_items": round(sum(e["meta"]["context_items"] for e in rag) / max(1, len(rag)), 1),
        "ctx_bug_types": dict(sorted(ctx_bugs.items())),
        "findings_per_example": dict(sorted(Counter(len(e["meta"]["bugs"]) for e in examples).items())),
        "minutes": round((time.perf_counter() - started) / 60, 1),
    }
    (out / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
