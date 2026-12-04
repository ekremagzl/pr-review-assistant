import functools


def memoize(func):
    """Fonksiyonun sonucunu İLK çağrıda saklar ve sonra hep onu döndürür.

    Argümanlara bakmaz: yalnızca argümansız fonksiyonlar (ör. ayar dosyasını okuma) için kullanın.
    """
    cache = {}

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if "value" not in cache:
            cache["value"] = func(*args, **kwargs)
        return cache["value"]

    return wrapper


def isbn_digits(isbn):
    return "".join(ch for ch in isbn if ch.isdigit() or ch == "X")
