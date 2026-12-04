"""08_blog: her işaretli hatanın gerçekten hata olduğunu kodu çalıştırarak gösterir."""
import inspect
import json
import sys
import tempfile
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _verify import Request, check, done, workspace  # noqa: E402

bucket = tempfile.mkdtemp(prefix="bucket_")
workspace(Path(__file__).resolve().parent, {"BLOG_DB": ":memory:", "BLOG_BUCKET": bucket})
from blog import db, i18n, posts  # noqa: E402
from blog.routes import media  # noqa: E402
from blog.routes import posts as post_routes  # noqa: E402
from blog.text import slugify  # noqa: E402

db.create_tables()
for i in range(1, 4):
    db.execute("INSERT INTO posts (author_id, title, slug, body, status) VALUES (1, ?, ?, ?, 'published')",
               (f"Yazı {i}", f"yazi-{i}", "x " * 20000))
P, M = post_routes.PostRoutes(), media.MediaRoutes()
user = {"id": 1}

# posts.py:22 toplam için bütün yazılar gövdeleriyle yükleniyor
loaded = []
real_all = posts.all_posts
post_routes.all_posts = lambda: (lambda rows: (loaded.append(sum(len(r["body"]) for r in rows)), rows)[1])(real_all())
r = P.index(Request(args={"page": "1"}))
check("posts.py:22 sayı için bütün gövdeler yükleniyor", r["total"] == 3 and loaded[0] > 100_000, f"{loaded[0]} karakter gövde")

# posts.py:26 slugify'dan farklı adres
r = P.create(Request(user=user, json={"title": "Şubat'ta İstanbul: 10 öneri", "body": "..."}))
check("posts.py:26 elle yazılan slug, repodaki slugify ile uyuşmuyor", r["slug"] != slugify("Şubat'ta İstanbul: 10 öneri"),
      f"{r['slug']!r} / slugify: {slugify('Şubat' + chr(39) + 'ta İstanbul: 10 öneri')!r}")

# posts.py:31 modülün iç fonksiyonu kullanılıyor (açık sürüm: get_post)
src = inspect.getsource(post_routes.PostRoutes.share_card)
check("posts.py:31 _fetch_post_row modül dışından çağrılıyor", "_fetch_post_row(" in src and hasattr(posts, "get_post"))

# posts.py:40 dil süreç genelinde değişiyor
P.preview(Request(user=user, args={"lang": "en"}), 1)
check("posts.py:40 önizleme sonrası başka istekler de İngilizce", i18n.translate("read_more") == "Read more", i18n.translate("read_more"))

# posts.py:50 finally içindeki return hatayı yutuyor
r = P.import_feed(Request(user=user, body=b'{"items": [{"title": "a", "slug": "a", "body": "."}, {"title": "b"}]}'))
check("posts.py:50 KeyError yutuldu, hata yerine başarılı cevap", r == {"imported": 1}, str(r))

# media.py:14 sözleşme herkese açık CDN'e
r = M.upload_contract(Request(user=user, body=b"%PDF sozlesme"))
check("media.py:14 sözleşme herkese açık, süresiz adreste", r["url"] == "https://cdn.example.com/contracts/1.pdf"
      and (Path(bucket) / "public/contracts/1.pdf").exists(), r["url"])

# media.py:20 dosyalar kapatılmıyor (with yok): ResourceWarning
imp = Path(tempfile.mkdtemp(prefix="import_"))
for n in ("a.png", "b.png"):
    (imp / n).write_bytes(b"png")
media.IMPORT_DIR = str(imp)
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    M.import_images(Request(user=user))
    import gc
    gc.collect()
unclosed = [w for w in caught if issubclass(w.category, ResourceWarning)]
check("media.py:20 açılan dosyalar kapatılmıyor", len(unclosed) == 2, f"{len(unclosed)} ResourceWarning")
done()
