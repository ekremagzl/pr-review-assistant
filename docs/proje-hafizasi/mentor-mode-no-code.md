---
name: mentor-mode-no-code
description: pr-review-assistant code-writing mode per work package — İP1 Claude implemented; İP2 (from 2026-11-11) user writes, Claude only guides and reviews
metadata:
  type: feedback
---

İP1 (until 2026-11-10): user asked Claude to implement step by step ("sen bana iş paketi 1'i bitir adım adım gidelim").
İP2 (from 2026-11-11): user chose "Sen yönlendir, ben yazayım" — the user writes all project code; Claude explains what to do next, which APIs/concepts to look up, how to verify each step, and reviews code the user wrote. Claude does not write or edit project code unless the user explicitly asks again.

**Why:** It's their graduation project (KTO Karatay); after the advisor's critique ([[advisor-feedback-local-llm]]) they want to own and understand the implementation.
**How to apply:** For İP2 work, give step-by-step guidance in Turkish with checkpoints ("bittiğini nasıl anlarsın"), small hints rather than full code, and review what they paste. Ask before touching any project file. Running read-only checks (tests, git status, model probes) is fine.

**Güncelleme 2026-11-28:** İP2 sunumuna (2026-12-01 Salı) 3 gün kala repoda İP2 kodu yoktu. Kullanıcı "Sen yaz, ben takip edeyim" dedi → İP2'nin kalanını Claude yazıyor, her parçayı Türkçe açıklıyor; kullanıcı test edip takip ediyor.
