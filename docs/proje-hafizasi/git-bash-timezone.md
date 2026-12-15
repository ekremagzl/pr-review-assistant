---
name: git-bash-timezone
description: "Bu dizüstünde Git Bash'te TZ=Europe/Istanbul çalışmaz, sessizce UTC verir; TR saati için düz `date` ya da PowerShell Get-Date kullan"
metadata:
  type: feedback
---

Git Bash'te `TZ=Europe/Istanbul date` saat dilimi verisi olmadığı için UTC gösteriyor (3 saat geri). 13 Aralık 2026'da bu yüzden saati 08:03 sandım, gerçekte 11:03'tü; kullanıcı "Türkiye saati ile 11 değil miydi" diye düzeltti ve 11:05'i bekleyen betik 14:05'e kadar bekleyecekti.

**Why:** Gemini ücretsiz kotası 11:00 TR'de yenileniyor ([[gemini-free-quota-plan]]); yanlış saat günü kaçırtır.
**How to apply:** TR saati için düz `date` (Windows yerel saati, TSS) ya da `powershell Get-Date` kullan; zamanlı bekleme döngülerinde de `TZ=` verme.
