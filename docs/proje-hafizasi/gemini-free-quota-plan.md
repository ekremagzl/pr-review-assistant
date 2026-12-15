---
name: gemini-free-quota-plan
description: Gemini Y1/Y2 ölçümü 14 Aralık'ta bitti (62/62, ücretsiz katman, 3 gün); sonuçlar docs/dortlu-deney.md
metadata:
  type: project
---

Gemini ölçümü (`eval/gemini_newset.py`) ücretsiz katmanda 12–14 Aralık 2026'da bitti: 20 + 21 + 21 istem (kota ~11:00 TR'de yenilenir, günde model başına ~20–21 istek). Hepsi `gemini-3.6-flash` sürümünden döndü.

Sonuç (dörtlü deney, `docs/dortlu-deney.md`): B1 F1 Gemini 0,810 / gpt-oss 0,427; B2 bağlam hatası (elle) RAG'sız 7 → RAG'lı 28/30 (gpt-oss 8 → 16); B3 F1 Gemini 0,562 → 0,800, gpt-oss 0,364 → 0,345. Elle kararlar `eval/rag_cases/elle_dogrulama_G2_kararlar.json` (Claude, 13 Ara).

**Why:** danışmanın "RAG'sız ve RAG'lı yan yana" isteğinin cevabı ([[advisor-feedback-rag]]).
**How to apply:** rapor/sunumda bu tablolar kullanılır; ölçüm tekrarlanmaz. Bkz. [[ip3-deadline-2026-12-22]].
