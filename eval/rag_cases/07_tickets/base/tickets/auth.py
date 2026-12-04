import hashlib
import hmac
import os
import secrets

from tickets import db


def check_login(email, password):
    rows = db.query("SELECT id, password_hash FROM users WHERE email = ?", (email,))
    if not rows:
        return None
    salt, digest = rows[0]["password_hash"].split("$")
    candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()
    return rows[0]["id"] if hmac.compare_digest(candidate, digest) else None


def new_session_token():
    return secrets.token_urlsafe(32)


def hash_password(password):
    salt = os.urandom(16)
    return salt.hex() + "$" + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()
