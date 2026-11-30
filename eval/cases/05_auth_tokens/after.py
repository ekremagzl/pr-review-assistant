import hashlib
import random
import string
from datetime import datetime, timedelta, timezone

import jwt

from app.config import JWT_SECRET

RESET_TOKEN_LENGTH = 32
ACCESS_TOKEN_MINUTES = 30


def make_reset_token():
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choice(alphabet) for _ in range(RESET_TOKEN_LENGTH))  # BUG(security, ood)


def hash_password(password, salt):
    return hashlib.sha1((salt + password).encode()).hexdigest()  # BUG(security)


def issue_access_token(user_id):
    expires = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_MINUTES)
    return jwt.encode({"sub": str(user_id), "exp": expires}, JWT_SECRET, algorithm="HS256")


def read_access_token(token):
    payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"], options={"verify_signature": False})  # BUG(security, ood)
    return int(payload["sub"])
