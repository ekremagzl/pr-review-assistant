"""Gerçek hata kayıtlarının PR'a çevrilmesi (training/real_data.py)."""

import difflib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "training"))

from real_data import Skip, apply_patch, convert, find_labels, remove_functions  # noqa: E402


def unified(path, old, new):
    body = difflib.unified_diff(old.split("\n"), new.split("\n"), f"a/{path}", f"b/{path}", lineterm="")
    return f"diff --git a/{path} b/{path}\n" + "\n".join(body) + "\n"


CLEAN = '''import os


def first(items):
    """İlk eleman."""
    if not items:
        return None
    return items[0]


class Box:
    size = 3

    def area(self, w, h):
        return w * h

    def label(self):
        return first(["a"])
'''
WRONG_OP = CLEAN.replace("return w * h", "return w + h")
NO_CHECK = CLEAN.replace("    if not items:\n        return None\n", "")


def rec(source, old, new):
    return {"source": source, "patch": unified("pkg/box.py", old, new)}


def test_apply_patch_roundtrip_and_mismatch():
    patch = unified("pkg/box.py", CLEAN, WRONG_OP)
    assert apply_patch(CLEAN, patch) == WRONG_OP
    with pytest.raises(ValueError):
        apply_patch(CLEAN.replace("w * h", "w - h"), patch)


def test_changed_line_is_labelled():
    (lb,) = find_labels("pkg/box.py", WRONG_OP, CLEAN)
    assert (lb.kind, lb.function) == ("changed", "Box.area")
    assert WRONG_OP.split("\n")[lb.line - 1].strip() == "return w + h"


def test_missing_check_points_to_next_line():
    (lb,) = find_labels("pkg/box.py", NO_CHECK, CLEAN)
    assert (lb.kind, lb.function) == ("missing", "first")
    assert NO_CHECK.split("\n")[lb.line - 1].strip() == "return items[0]"


def test_comment_docstring_and_import_changes_are_ignored():
    other = CLEAN.replace("İlk eleman.", "İlk elemanı verir.").replace("import os", "import os\nimport sys")
    other = other.replace("    size = 3", "    size = 3\n    # not")
    assert find_labels("pkg/box.py", CLEAN, other) == []


def test_swapped_operands_are_ignored_only_for_numbers():
    number = CLEAN.replace("return w * h", "return w + 1")
    assert find_labels("pkg/box.py", number.replace("w + 1", "1 + w"), number) == []
    text = CLEAN.replace("return w * h", "return w + h")
    assert len(find_labels("pkg/box.py", text.replace("w + h", "h + w"), text)) == 1


def test_moved_code_is_one_label():
    """Atama, kullanıldığı yerin altına taşınmış: tek hata, ilk yerde."""
    body = ["def f(xs):", "    out = []", *[f"    out.append(xs[{i}])" for i in range(8)], "    return out", ""]
    moved = [body[0], *body[2:10], body[1], *body[10:]]
    (lb,) = find_labels("f.py", "\n".join(moved), "\n".join(body))
    assert (lb.line, lb.kind) == (2, "missing")


def test_class_level_change_is_skipped():
    with pytest.raises(Skip):
        find_labels("pkg/box.py", CLEAN.replace("size = 3", "size = 4"), CLEAN)


def test_both_sources_give_the_same_pr():
    """SWE-smith yaması hatayı ekler, SWE-rebench yaması düzeltir; ikisi de aynı hatalı PR'ı vermeli."""
    smith = convert(rec("smith", CLEAN, WRONG_OP), {"pkg/box.py": CLEAN})
    rebench = convert(rec("rebench", WRONG_OP, CLEAN), {"pkg/box.py": WRONG_OP})
    assert smith["bug"][2] == rebench["bug"][2]


def test_diff_only_adds_and_hides_the_fix():
    out = convert(rec("smith", CLEAN, WRONG_OP), {"pkg/box.py": CLEAN})
    base, head, diff = out["bug"]
    assert "+        return w + h" in diff and "w * h" not in diff
    assert not [ln for ln in diff.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    assert "def area" not in base["pkg/box.py"] and "def label" in base["pkg/box.py"]
    assert head["pkg/box.py"] == WRONG_OP
    assert "+        return w * h" in out["clean"][2]


def test_remove_functions_keeps_the_rest():
    left = remove_functions("pkg/box.py", CLEAN, {"first"})
    assert "def first" not in left and "class Box:" in left and "import os" in left
