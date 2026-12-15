---
name: advisor-feedback-agents
description: "2026-12-11 danışman \"birden fazla ajan olsa iyi olur\" dedi; kullanıcı \"abartmayalım, AWS beklerken arka planda başla, olursa ekleriz\" dedi"
metadata:
  type: project
---

Danışman 2026-12-11'de projede birden fazla ajan olmasının iyi olacağını söyledi. Kullanıcı: "abartmayalım"; AWS kota cevabını beklerken ajan çalışmasına başla, işe yararsa projeye ekleriz, yaramazsa eklemeyiz.

**Why:** Ajan resmi İP3 maddelerinde yok; teslim 22 Aralık ([[ip3-deadline-2026-12-22]]). İş, ana model gpt-oss:20b'nin yanlış alarm sorununa yönelik ([[optimized-path-kaggle-bench]]).

**How to apply:** Ayrı dal `feature/ip3-agent`. İki ajan: inceleyici (mevcut review_diff) + doğrulayıcı (app/agents.py, VERIFIER_ENABLED). Ölçüm eval/kaggle_agents.py, inceleyici yeniden çalışmaz. Karar kuralı docs/ajan-deneyi.md'de sonuçlardan önce yazıldı ve kullanıcı 11 Ara onayladı (B1 F1 +0,03, bağlam hatası ≥12/30, B2 RAG'lı FP <20); sonuç görüldükten sonra kural değiştirilmez. Üçüncü ajan (araçla bağlam arayan) önerme; kullanıcı abartmayalım dedi. AWS ve dörtlü deney önceliği kaymasın.

**Sonuç (11 Ara akşam):** Kurala göre EKLENMEZ: B1 F1 0,427→0,405 (1. şart ✗), bağlam 15/30 ✓, B2 RAG'lı FP 20→16 ✓. B3 F1 0,345→0,432, FP 31→12 (olumlu gözlem). Süre +10–18 sn (B2 RAG'lı 72 sn). Ayrıntı docs/ajan-deneyi.md 'Sonuç'. Kod feature/ip3-agent dalında commit 6eef194 (11 Ara), push yok, ana dala alınmayacak. İstem değiştirilip aynı sette yeniden ölçülmeyecek. Danışmana olumsuz sonucu nasıl sunacağı kullanıcının kararı.
