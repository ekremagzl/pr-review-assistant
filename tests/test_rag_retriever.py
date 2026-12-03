"""Getirme (retriever) testleri: veritabanı ve embedding modeli olmadan, bellekte çalışır."""

import hashlib
import re

from app.rag.embedder import chunk_text
from app.rag.chunker import chunk_source
from app.rag.retriever import (
    REASON_CALLEE,
    REASON_CALLER,
    REASON_CLASS,
    REASON_SIMILAR,
    added_line_texts,
    retrieve,
)
from app.rag.store import MemoryStore

REPO, BASE = "demo/shop", "base123"

BASE_FILES = {
    "shop/users.py": '''from shop import db


def get_user(user_id):
    row = db.find("users", user_id)
    if row is None:
        return None
    return row
''',
    "shop/mail.py": '''def send_email(to, subject, body=""):
    print("mail", to, subject)
''',
    "shop/routes/admin.py": '''from shop.security import require_admin
from shop import db


class AdminRoutes:
    prefix = "/admin"

    @require_admin
    def list_users(self, request):
        return db.all("users")

    @require_admin
    def ban_user(self, request, user_id):
        db.update("users", user_id, banned=True)
''',
    "shop/reports.py": '''from shop.routes.admin import AdminRoutes


def nightly():
    return AdminRoutes().list_users(None)
''',
}

HEAD_ADMIN = BASE_FILES["shop/routes/admin.py"] + '''
    def notify_user(self, request, user_id):
        user = get_user(user_id)
        send_email("Hesabınız", user.email)
'''

DIFF = '''diff --git a/shop/routes/admin.py b/shop/routes/admin.py
--- a/shop/routes/admin.py
+++ b/shop/routes/admin.py
@@ -14,3 +14,8 @@ class AdminRoutes:
     @require_admin
     def ban_user(self, request, user_id):
         db.update("users", user_id, banned=True)
+
+    def notify_user(self, request, user_id):
+        user = get_user(user_id)
+        send_email("Hesabınız", user.email)
'''


class BagOfWordsEmbedder:
    """Test için deterministik "embedding": kelimeleri 768 kutuya dağıtır."""

    def _vec(self, text):
        v = [0.0] * 768
        for w in re.findall(r"[a-z_]+", text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 768] += 1.0
        return v

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


def make_store():
    store, emb = MemoryStore(), BagOfWordsEmbedder()
    chunks = [c for path, src in BASE_FILES.items() for c in chunk_source(path, src)]
    store.add(REPO, BASE, chunks, emb.embed_documents([chunk_text(c.file, c.name, c.code) for c in chunks]))
    return store, emb


def test_added_line_texts_uses_new_file_numbers():
    added = added_line_texts(DIFF)
    assert added["shop/routes/admin.py"] == {
        17: "",
        18: "    def notify_user(self, request, user_id):",
        19: "        user = get_user(user_id)",
        20: '        send_email("Hesabınız", user.email)',
    }


def test_callees_in_the_diff_are_fetched_from_other_files():
    store, emb = make_store()
    ctx = retrieve(DIFF, {"shop/routes/admin.py": HEAD_ADMIN}, store, emb, REPO, BASE)
    callee = {it.chunk.name: it.chunk.file for it in ctx.items if it.reason == REASON_CALLEE}
    assert callee["get_user"] == "shop/users.py"      # None dönebilir: bağlam hatası
    assert callee["send_email"] == "shop/mail.py"     # argüman sırası: bağlam hatası
    assert ctx.changed == ["AdminRoutes.notify_user"]


def test_class_of_changed_method_and_similar_methods_are_included():
    store, emb = make_store()
    ctx = retrieve(DIFF, {"shop/routes/admin.py": HEAD_ADMIN}, store, emb, REPO, BASE, min_similarity=0.0)
    reasons = {(it.chunk.name, it.reason) for it in ctx.items}
    assert ("AdminRoutes", REASON_CLASS) in reasons
    # Diğer admin metotları @require_admin taşıyor: model eksik dekoratörü bunlardan görebilir
    assert any(it.reason == REASON_SIMILAR and it.chunk.name.startswith("AdminRoutes.") for it in ctx.items)


def test_callers_of_a_changed_function_are_included():
    head = BASE_FILES["shop/routes/admin.py"].replace('db.all("users")', 'db.all("users", limit=10)')
    diff = '''diff --git a/shop/routes/admin.py b/shop/routes/admin.py
--- a/shop/routes/admin.py
+++ b/shop/routes/admin.py
@@ -8,3 +8,3 @@ class AdminRoutes:
     @require_admin
     def list_users(self, request):
-        return db.all("users")
+        return db.all("users", limit=10)
'''
    store, emb = make_store()
    ctx = retrieve(diff, {"shop/routes/admin.py": head}, store, None, REPO, BASE)
    callers = [it.chunk.name for it in ctx.items if it.reason == REASON_CALLER]
    assert callers == ["nightly"]
    # değişen fonksiyonun eski hali bağlama girmez (diff zaten gösteriyor)
    assert all(it.chunk.name != "AdminRoutes.list_users" for it in ctx.items)


def test_budget_is_respected_and_render_has_no_line_numbers():
    store, emb = make_store()
    ctx = retrieve(DIFF, {"shop/routes/admin.py": HEAD_ADMIN}, store, emb, REPO, BASE, token_budget=60)
    assert ctx.tokens <= 60
    text = ctx.render()
    assert text.startswith("### shop/users.py:4-8 · get_user — diff'te çağrılıyor")
    assert "```python" in text


def test_without_head_files_names_come_from_added_lines():
    store, emb = make_store()
    ctx = retrieve(DIFF, {}, store, None, REPO, BASE)
    assert {it.chunk.name for it in ctx.items} >= {"get_user", "send_email"}
