"""Doğrulama katmanı (app/validate.py) testleri.

Çalıştırma (proje klasöründen):  python -m pytest -q
"""

import json
from pathlib import Path

from app.review import ReviewResult, annotate_diff, format_review_comment
from app.validate import REASON_DUPLICATE, REASON_FILE, REASON_LINE, added_lines, validate_result

ROOT = Path(__file__).resolve().parent.parent

# İki dosyalı örnek diff: biri mevcut dosyada değişiklik (bağlam + silinen + eklenen satırlar, iki hunk),
# diğeri yeni dosya. Bir dosya da siliniyor (ona yorum yazılamaz).
DIFF = """\
diff --git a/app/payments/refunds.py b/app/payments/refunds.py
index 1111111..2222222 100644
--- a/app/payments/refunds.py
+++ b/app/payments/refunds.py
@@ -10,4 +10,5 @@ def refund(order):
     total = order.total
-    log(total)
+    log(order.card_number)
+    send(total)
     return total
     # son
@@ -40,2 +41,3 @@ def cancel(order):
     order.cancel()
+    notify(order)
     return True
\\ No newline at end of file
diff --git a/app/utils.py b/app/utils.py
new file mode 100644
index 0000000..3333333
--- /dev/null
+++ b/app/utils.py
@@ -0,0 +1,3 @@
+def helper(x):
+    return eval(x)
+
diff --git a/old.py b/old.py
deleted file mode 100644
index 4444444..0000000
--- a/old.py
+++ /dev/null
@@ -1,1 +0,0 @@
-print("eski")
"""


def finding(file="app/payments/refunds.py", line=11, category="security", severity="high", title="Kart numarası loglanıyor"):
    return {"file": file, "line": line, "category": category, "severity": severity,
            "title": title, "explanation": "...", "suggestion": "..."}


def run(*findings, diff=DIFF):
    result = ReviewResult.model_validate({"summary": "özet", "findings": list(findings)})
    return validate_result(result, diff)


# --------------------------------------------------------------------------- added_lines
def test_added_lines_counts_like_annotate_diff():
    assert added_lines(DIFF) == {"app/payments/refunds.py": {11, 12, 42}, "app/utils.py": {1, 2, 3}}


def test_added_lines_matches_numbers_the_model_sees_on_testset():
    """Test setindeki her diff için: modelin gördüğü '+' satır numaraları = doğrulamanın kabul ettiği satırlar."""
    cases = json.loads((ROOT / "eval" / "testset.json").read_text(encoding="utf-8"))["cases"]
    for case in cases:
        shown = {int(ln[:5]) for ln in annotate_diff(case["diff"]).splitlines() if ln[6:7] == "+" and ln[:5].strip()}
        assert set().union(*added_lines(case["diff"]).values()) == shown, case["id"]
        for bug in case["bugs"]:  # etiketli her hata eklenen bir satırda
            assert bug["line"] in added_lines(case["diff"])[case["path"]], (case["id"], bug["line"])


# --------------------------------------------------------------------------- kurallar
def test_valid_finding_is_kept():
    kept, rejected = run(finding())
    assert len(kept.findings) == 1 and rejected == []


def test_context_and_unknown_lines_are_rejected():
    kept, rejected = run(finding(line=10), finding(line=13), finding(line=999))  # bağlam, bağlam, dosyada yok
    assert kept.findings == []
    assert [r.reason for r in rejected] == [REASON_LINE] * 3


def test_file_path_is_resolved_when_unambiguous():
    kept, _ = run(finding(file="refunds.py"), finding(file="b/app/utils.py", line=2), finding(file="./app/utils.py", line=1))
    assert [f.file for f in kept.findings] == ["app/payments/refunds.py", "app/utils.py", "app/utils.py"]


def test_unknown_or_deleted_file_is_rejected():
    kept, rejected = run(finding(file="app/other.py"), finding(file="old.py", line=1))
    assert kept.findings == [] and [r.reason for r in rejected] == [REASON_FILE] * 2


def test_single_file_diff_accepts_any_file_name():
    single = DIFF.split("diff --git a/app/utils.py")[0]
    kept, _ = run(finding(file="payments.py"), diff=single)
    assert kept.findings[0].file == "app/payments/refunds.py"


def test_duplicates_keep_most_severe():
    kept, rejected = run(finding(severity="low"), finding(severity="high"), finding(severity="medium"))
    assert len(kept.findings) == 1 and kept.findings[0].severity.value == "high"
    assert [r.reason for r in rejected] == [REASON_DUPLICATE] * 2


def test_same_line_different_category_is_not_duplicate():
    kept, rejected = run(finding(category="security"), finding(category="bug_risk"))
    assert len(kept.findings) == 2 and rejected == []


# --------------------------------------------------------------------------- yorum notu
def test_comment_footer_mentions_rejected_count():
    kept, _ = run(finding())
    assert "Doğrulama: 3 bulgu elendi" in format_review_comment(kept, "o/r", "abcdef123", "m", 1.0, 3)
    assert "Doğrulama" not in format_review_comment(kept, "o/r", "abcdef123", "m", 1.0, 0)
