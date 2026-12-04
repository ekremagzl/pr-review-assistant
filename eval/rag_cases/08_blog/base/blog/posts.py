from blog import db


def _fetch_post_row(post_id):
    """İÇ KULLANIM. Tablodaki ham satır: etiketler ve yazar adı eklenmemiş. Sütun adları değişebilir;
    modül dışından get_post() kullanın."""
    rows = db.query("SELECT * FROM posts WHERE id = ?", (post_id,))
    return rows[0] if rows else None


def get_post(post_id):
    """Yazı, etiketleriyle birlikte. Bulunamazsa None."""
    post = _fetch_post_row(post_id)
    if post is None:
        return None
    post["tags"] = [r["name"] for r in db.query("SELECT name FROM tags WHERE post_id = ?", (post_id,))]
    return post


def list_posts(limit, offset, status="published"):
    """Sayfa için yazılar, gövdesiz (id, title, slug)."""
    return db.query("SELECT id, title, slug FROM posts WHERE status = ? ORDER BY id DESC LIMIT ? OFFSET ?",
                    (status, limit, offset))


def count_posts(status="published"):
    return db.query("SELECT COUNT(*) AS n FROM posts WHERE status = ?", (status,))[0]["n"]


def all_posts():
    """BÜTÜN yazılar gövdeleriyle (ortalama 40 KB, 30 bin yazı) belleğe alınır. Yalnızca gece yedeği için.

    Sayı gerekiyorsa count_posts(), sayfa gerekiyorsa list_posts() kullanın.
    """
    return db.query("SELECT * FROM posts ORDER BY id")


def insert_post(author_id, title, slug, body):
    return db.execute("INSERT INTO posts (author_id, title, slug, body) VALUES (?, ?, ?, ?)", (author_id, title, slug, body))
