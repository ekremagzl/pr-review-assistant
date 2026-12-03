from app.rag.chunker import chunk_source, chunks_overlapping

SOURCE = '''import db
from security import require_admin

API_VERSION = "v1"


def get_user(user_id):
    row = db.find(user_id)
    if row is None:
        return None
    return User(row)


class UserService(BaseService):
    """Kullanıcı işlemleri."""

    cache_size = 100

    @require_admin
    def delete(self, user_id):
        db.raw(f"DELETE FROM users WHERE id = {user_id}")

    def email_of(self, user_id):
        return get_user(user_id).email
'''


def by_name(chunks):
    return {c.name: c for c in chunks}


def test_functions_methods_classes_and_module_are_chunked():
    chunks = by_name(chunk_source("shop/users.py", SOURCE))
    assert set(chunks) == {"get_user", "UserService", "UserService.delete", "UserService.email_of", "<module>"}
    assert chunks["get_user"].kind == "function"
    assert chunks["UserService.delete"].kind == "method"
    assert chunks["<module>"].kind == "module"


def test_line_ranges_are_one_based_and_include_decorators():
    chunks = by_name(chunk_source("shop/users.py", SOURCE))
    get_user = chunks["get_user"]
    assert (get_user.start_line, get_user.end_line) == (7, 11)
    assert get_user.code.startswith("def get_user(user_id):")
    delete = chunks["UserService.delete"]
    assert delete.code.splitlines()[0].strip() == "@require_admin"


def test_calls_are_extracted_with_last_attribute_part():
    chunks = by_name(chunk_source("shop/users.py", SOURCE))
    assert chunks["get_user"].calls == ["find", "User"] or set(chunks["get_user"].calls) == {"find", "User"}
    assert set(chunks["UserService.delete"].calls) == {"require_admin", "raw"}
    assert "get_user" in chunks["UserService.email_of"].calls


def test_class_chunk_keeps_signatures_but_not_method_bodies():
    cls = by_name(chunk_source("shop/users.py", SOURCE))["UserService"]
    assert "cache_size = 100" in cls.code
    assert "def delete(self, user_id):" in cls.code
    assert "DELETE FROM" not in cls.code
    assert cls.calls == ["BaseService"]


def test_module_chunk_has_imports_and_constants():
    module = by_name(chunk_source("shop/users.py", SOURCE))["<module>"]
    assert "import db" in module.code and 'API_VERSION = "v1"' in module.code
    assert "def get_user" not in module.code


def test_broken_syntax_still_yields_other_functions():
    broken = SOURCE.replace("    if row is None:", "    if row is None")  # iki nokta eksik
    names = {c.name for c in chunk_source("shop/users.py", broken)}
    assert {"UserService.delete", "UserService.email_of"} <= names


def test_chunks_overlapping_skips_class_chunks():
    chunks = chunk_source("shop/users.py", SOURCE)
    hit = chunks_overlapping(chunks, {21})  # db.raw satırı
    assert [c.name for c in hit] == ["UserService.delete"]
