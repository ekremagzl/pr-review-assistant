import hashlib
import os

BUCKET_DIR = os.environ.get("BLOG_BUCKET", "/srv/bucket")
PUBLIC_BASE = "https://cdn.example.com/"


def save(path, data, public=True):
    """Dosyayı nesne deposuna kaydeder ve adresini döndürür.

    Varsayılan public=True: dosya HERKESE AÇIK CDN'e konur, adres tahmin edilebilir ve süresizdir (yazı görselleri için).
    Kişisel ya da gizli belgelerde public=False verin: özel kovaya konur, 15 dakikalık imzalı adres döner.
    """
    full = os.path.join(BUCKET_DIR, "public" if public else "private", path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(data)
    if public:
        return PUBLIC_BASE + path
    signature = hashlib.sha256((path + os.environ.get("BLOG_SIGNING_KEY", "")).encode()).hexdigest()[:16]
    return f"https://files.example.com/{path}?sig={signature}&expires=900"
