# Değerlendirme sonuçları

## Genel sonuç

| Model | Doğru (TP) | Yanlış alarm (FP) | Kaçırılan (FN) | Precision | Recall | F1 | Recall (eğitimde görülen tür) | Recall (görülmeyen tür) | Hatasız PR'larda yanlış alarm | Hatalı JSON / hata | Ort. süre |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_gemini | 26 | 1 | 7 | %96 | %79 | %87 | %78 | %80 | 1 | 0 | 30.8 sn |
| A_gemini + doğrulama | 26 | 1 | 7 | %96 | %79 | %87 | %78 | %80 | 1 | 0 | 30.8 sn |
| B_base_7b | 15 | 41 | 18 | %27 | %45 | %34 | %39 | %53 | 12 | 0 | 279.7 sn |
| B_base_7b + doğrulama | 15 | 30 | 18 | %33 | %45 | %38 | %39 | %53 | 11 | 0 | 279.7 sn |
| C1_finetuned_v1 | 12 | 1 | 21 | %92 | %36 | %52 | %56 | %13 | 0 | 0 | 57.2 sn |
| C1_finetuned_v1 + doğrulama | 12 | 1 | 21 | %92 | %36 | %52 | %56 | %13 | 0 | 0 | 57.2 sn |
| C2_finetuned_v2 | 14 | 0 | 19 | %100 | %42 | %60 | %56 | %27 | 0 | 0 | 71.1 sn |
| C2_finetuned_v2 + doğrulama | 14 | 0 | 19 | %100 | %42 | %60 | %56 | %27 | 0 | 0 | 71.1 sn |
| C3_finetuned_v3 | 15 | 2 | 18 | %88 | %45 | %60 | %78 | %7 | 0 | 0 | 76.2 sn |
| C3_finetuned_v3 + doğrulama | 15 | 2 | 18 | %88 | %45 | %60 | %78 | %7 | 0 | 0 | 76.2 sn |

## Kategoriye göre recall

| Model | security | bug_risk | performance | readability |
|---|---|---|---|---|
| A_gemini | %100 | %77 | %40 | %50 |
| A_gemini + doğrulama | %100 | %77 | %40 | %50 |
| B_base_7b | %69 | %31 | %20 | %50 |
| B_base_7b + doğrulama | %69 | %31 | %20 | %50 |
| C1_finetuned_v1 | %54 | %23 | %20 | %50 |
| C1_finetuned_v1 + doğrulama | %54 | %23 | %20 | %50 |
| C2_finetuned_v2 | %38 | %38 | %60 | %50 |
| C2_finetuned_v2 + doğrulama | %38 | %38 | %60 | %50 |
| C3_finetuned_v3 | %62 | %23 | %40 | %100 |
| C3_finetuned_v3 + doğrulama | %62 | %23 | %40 | %100 |

## PR bazında (TP / FP / FN)

| PR | A_gemini | A_gemini + doğrulama | B_base_7b | B_base_7b + doğrulama | C1_finetuned_v1 | C1_finetuned_v1 + doğrulama | C2_finetuned_v2 | C2_finetuned_v2 + doğrulama | C3_finetuned_v3 | C3_finetuned_v3 + doğrulama |
|---|---|---|---|---|---|---|---|---|---|---|
| 01_demo_user_service | 7 / 0 / 1 | 7 / 0 / 1 | 4 / 0 / 4 | 4 / 0 / 4 | 6 / 0 / 2 | 6 / 0 / 2 | 6 / 0 / 2 | 6 / 0 / 2 | 6 / 1 / 2 | 6 / 1 / 2 |
| 02_refunds | 2 / 0 / 2 | 2 / 0 / 2 | 3 / 6 / 1 | 3 / 4 / 1 | 0 / 0 / 4 | 0 / 0 / 4 | 0 / 0 / 4 | 0 / 0 / 4 | 0 / 0 / 4 | 0 / 0 / 4 |
| 03_uploads | 2 / 0 / 1 | 2 / 0 / 1 | 3 / 6 / 0 | 3 / 4 / 0 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 |
| 04_sales_report | 3 / 0 / 1 | 3 / 0 / 1 | 1 / 4 / 3 | 1 / 4 / 3 | 1 / 0 / 3 | 1 / 0 / 3 | 2 / 0 / 2 | 2 / 0 / 2 | 2 / 0 / 2 | 2 / 0 / 2 |
| 05_auth_tokens | 3 / 0 / 0 | 3 / 0 / 0 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 | 1 / 0 / 2 |
| 06_notifier | 3 / 0 / 0 | 3 / 0 / 0 | 0 / 5 / 3 | 0 / 5 / 3 | 1 / 0 / 2 | 1 / 0 / 2 | 2 / 0 / 1 | 2 / 0 / 1 | 1 / 0 / 2 | 1 / 0 / 2 |
| 07_inventory | 3 / 0 / 1 | 3 / 0 / 1 | 1 / 1 / 3 | 1 / 1 / 3 | 1 / 1 / 3 | 1 / 1 / 3 | 1 / 0 / 3 | 1 / 0 / 3 | 1 / 1 / 3 | 1 / 1 / 3 |
| 08_settings | 3 / 0 / 1 | 3 / 0 / 1 | 2 / 7 / 2 | 2 / 1 / 2 | 1 / 0 / 3 | 1 / 0 / 3 | 1 / 0 / 3 | 1 / 0 / 3 | 3 / 0 / 1 | 3 / 0 / 1 |
| 09_clean_pagination | 0 / 1 / 0 | 0 / 1 / 0 | 0 / 3 / 0 | 0 / 3 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 10_clean_email_templates | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 9 / 0 | 0 / 8 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

Eşleşme kuralı: satır ±3 ve aynı kategori. Modeller: A_gemini = `gemini-3.5-flash (thinking=low)`; A_gemini + doğrulama = `gemini-3.5-flash (thinking=low)`; B_base_7b = `ollama/qwen2.5-coder:7b`; B_base_7b + doğrulama = `ollama/qwen2.5-coder:7b`; C1_finetuned_v1 = `ollama/pr-reviewer-7b (v1)`; C1_finetuned_v1 + doğrulama = `ollama/pr-reviewer-7b (v1)`; C2_finetuned_v2 = `ollama/pr-reviewer-7b-v2`; C2_finetuned_v2 + doğrulama = `ollama/pr-reviewer-7b-v2`; C3_finetuned_v3 = `ollama/pr-reviewer-7b-v3`; C3_finetuned_v3 + doğrulama = `ollama/pr-reviewer-7b-v3`
