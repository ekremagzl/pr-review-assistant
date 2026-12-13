"""Dörtlü deneyin API tarafı (Y1 Gemini RAG'sız, Y2 Gemini RAG'lı) yeni test setinde.

    python eval/gemini_newset.py run       -> eval/gemini_yeni_sonuc.json (kaldığı yerden devam eder)
    python eval/gemini_newset.py import    -> eval/results/G2_*.json, eval/real_cases/results/G2_*.json,
                                              eval/rag_cases/<vaka>/results/G2_*.json/.html,
                                              eval/rag_cases/elle_dogrulama_G2.md; tablo ekrana yazılır

Yerel modelin (Y3, Y4) ölçümüyle birebir aynı koşullar:
- Aynı 62 istem: Bölüm 1 RAG'sız (20), Bölüm 2 RAG'sız ve RAG'lı (6 + 6), Bölüm 3 RAG'sız ve RAG'lı (15 + 15).
- RAG bağlamları yeniden üretilmez: Kaggle'da üretilip eval/kaggle_yeni_sonuc.json'a kaydedilenler aynen kullanılır.
  Böylece iki model aynı ek kodu görür; dizüstünde embedding çalışmaz.
- Aynı sistem istemi ve şema (app/review.py). Puanlama kaggle_newset.py'deki içe aktarmanın aynısıyla yapılır.

Model botun varsayılanı: gemini-3.5-flash, thinking=low. Bottaki yedek model zinciri KULLANILMAZ: bütün cevaplar aynı
modelden gelmeli. Yoğunluk (429/503) ya da zaman aşımında aynı model beklenip yeniden denenir.
Ücretsiz katmanda gönderilen içerik Google tarafından kullanılabilir; setteki kod açık kaynak (MIT/BSD/Apache) ya da
bu proje için yazılmış örneklerdir.
"""

import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "eval"), str(ROOT / "training")]

from app import config  # noqa: E402
from app.review import SYSTEM_PROMPT, ReviewResult, build_review_prompt  # noqa: E402
from kaggle_newset import B2_CASES, import_results, load_b1, load_b3  # noqa: E402

MODEL = "gemini-3.5-flash"
THINKING = "low"
SOURCE = ROOT / "eval" / "kaggle_yeni_sonuc.json"
OUT = ROOT / "eval" / "gemini_yeni_sonuc.json"
PAUSE_S = 7  # ücretsiz katmanın dakika sınırına takılmamak için istekler arası bekleme
TIMEOUT_S = 180
RETRIES = 6


def build_items(raw: dict) -> list[dict]:
    """Kaggle ölçümündeki istemlerin aynısı (kimlikler de aynı)."""
    ctx = lambda key: raw["contexts"][key].get("rendered") or None  # noqa: E731  (boş bağlam: RAG'sız istem gider)
    items = [{"id": f"b1/{cid}", "prompt": build_review_prompt(c["diff"])} for cid, c in load_b1().items()]
    for case in B2_CASES:
        diff = (ROOT / "eval" / "rag_cases" / case / "pr.diff").read_text(encoding="utf-8")
        items.append({"id": f"b2/{case}/norag", "prompt": build_review_prompt(diff)})
        items.append({"id": f"b2/{case}/rag", "prompt": build_review_prompt(diff, ctx(f"b2/{case}"))})
    for cid, c in load_b3().items():
        items.append({"id": f"b3/{cid}/norag", "prompt": build_review_prompt(c["diff"])})
        items.append({"id": f"b3/{cid}/rag", "prompt": build_review_prompt(c["diff"], ctx(f"b3/{cid}"))})
    return items


async def ask(client, prompt: str) -> dict:
    from google.genai import types

    t = time.perf_counter()
    r = await client.aio.models.generate_content(
        model=MODEL, contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT, response_mime_type="application/json", response_schema=ReviewResult,
            thinking_config=types.ThinkingConfig(thinking_level=THINKING)))
    u = r.usage_metadata
    return {"content": r.text, "seconds": round(time.perf_counter() - t, 1),
            "done_reason": str(r.candidates[0].finish_reason) if r.candidates else None,
            "model_version": r.model_version, "input_tokens": u.prompt_token_count or 0,
            "output_tokens": (u.candidates_token_count or 0), "thinking_tokens": u.thoughts_token_count or 0}


async def run():
    from google import genai
    from google.genai import types

    if not config.GEMINI_API_KEY:
        sys.exit("GEMINI_API_KEY .env'de yok")
    raw = json.loads(SOURCE.read_text(encoding="utf-8"))
    res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {
        "ollama": "-", "provider": "gemini-api", "source": f"Gemini API, thinking={THINKING}",
        "budget": raw["budget"], "embed_model": raw["embed_model"], "contexts": raw["contexts"],
        "models": {MODEL: {"items": {}}}}
    items = res["models"][MODEL]["items"]
    client = genai.Client(api_key=config.GEMINI_API_KEY, http_options=types.HttpOptions(
        timeout=TIMEOUT_S * 1000, retry_options=types.HttpRetryOptions(attempts=1)))
    todo = [it for it in build_items(raw) if "content" not in items.get(it["id"], {})]
    print(f"{len(todo)} istem kaldı", flush=True)
    for n, it in enumerate(todo, 1):
        for attempt in range(1, RETRIES + 1):
            try:
                items[it["id"]] = r = await ask(client, it["prompt"])
                print(f"{n:2}/{len(todo)} {it['id']:40} {r['seconds']:5} sn  {r['input_tokens']}+{r['output_tokens']}"
                      f" (+{r['thinking_tokens']} düşünme) token  {r['model_version']}", flush=True)
                break
            except Exception as e:
                wait = min(15 * 2 ** (attempt - 1), 240)
                msg = f"{type(e).__name__}: {e}"[:200]
                if "PerDay" in str(e):  # günlük kota (ücretsiz katman: model başına 20 istek) bitti: beklemek boşuna
                    OUT.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
                    sys.exit(f"günlük kota doldu ({it['id']}); yarın aynı komutla kaldığı yerden devam eder")
                print(f"   {it['id']} deneme {attempt}: {msg} -> {wait} sn bekleniyor", flush=True)
                items[it["id"]] = {"error": msg}
                if attempt < RETRIES:
                    await asyncio.sleep(wait)
        OUT.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        await asyncio.sleep(PAUSE_S)
    bad = [k for k, v in items.items() if "content" not in v]
    print(f"bitti -> {OUT.relative_to(ROOT).as_posix()}; cevapsız: {bad or 'yok'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["run"]:
        asyncio.run(run())
    elif sys.argv[1:] == ["import"]:
        import_results(str(OUT), prefix="G2_")
    else:
        sys.exit(__doc__)
