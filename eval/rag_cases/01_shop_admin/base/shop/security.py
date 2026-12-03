import functools
import hashlib
import os


class Forbidden(Exception):
    pass


def require_admin(handler):
    """Admin olmayan kullanıcıların isteğini reddeder. Bütün admin endpoint'lerinde kullanılmalı."""

    @functools.wraps(handler)
    def wrapper(self, request, *args, **kwargs):
        if not request.user or not request.user.get("is_admin"):
            raise Forbidden("admin yetkisi gerekli")
        return handler(self, request, *args, **kwargs)

    return wrapper


def hash_password(password):
    """ESKİ: v1 kullanıcılarını doğrulamak için duruyor. MD5 tuzsuz ve hızlıdır, yeni şifrelerde KULLANMAYIN;
    yerine hash_password_secure kullanın."""
    return hashlib.md5(password.encode()).hexdigest()


def hash_password_secure(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return salt.hex() + ":" + digest.hex()
