import re

_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def slugify(title, max_length=80):
    """Başlıktan adres parçası: Türkçe harfler sadeleşir, harf/rakam dışı her şey tek tireye döner.

    Ör. "Şubat'ta İstanbul: 10 öneri" -> "subatta-istanbul-10-oneri". Bütün adresler bununla üretilir.
    """
    text = title.translate(_TR).lower()
    text = re.sub(r"['’]", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:max_length].rstrip("-")


def excerpt(body, words=40):
    parts = body.split()
    return " ".join(parts[:words]) + ("…" if len(parts) > words else "")
