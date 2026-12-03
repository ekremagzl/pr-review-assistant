from app.review import build_review_prompt

DIFF = """diff --git a/a.py b/a.py
--- a/a.py
+++ b/a.py
@@ -1,1 +1,2 @@
 x = 1
+y = x / 0
"""


def test_prompt_without_context_is_unchanged_from_ip2():
    # İnce ayarlı model bu biçimle eğitildi; RAG kapalıyken tek bir karakter bile değişmemeli
    expected = "Aşağıdaki pull request diff'ini incele:\n\n```diff\n" + "\n".join([
        "diff --git a/a.py b/a.py", "--- a/a.py", "+++ b/a.py", "@@ -1,1 +1,2 @@",
        "    1  x = 1", "    2 +y = x / 0",
    ]) + "\n```"
    assert build_review_prompt(DIFF) == expected
    assert build_review_prompt(DIFF, None) == expected
    assert build_review_prompt(DIFF, "") == expected


def test_prompt_with_context_puts_context_before_the_diff():
    p = build_review_prompt(DIFF, "### b.py:1-2 · f — diff'te çağrılıyor\n```python\ndef f(): ...\n```")
    assert p.index("İlgili depo kodu") < p.index("### b.py:1-2") < p.index("## Diff") < p.index("+y = x / 0")
    assert "onlara bulgu yazma" in p
