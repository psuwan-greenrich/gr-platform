"""Password hashing and signed session tokens (standard library only)."""
import base64
import hashlib
import hmac
import os
import time


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$")
        test = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(test.hex(), digest)
    except ValueError:
        return False


def same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def make_session(secret: str, user_id: int, version: str, ttl: int = 12 * 3600) -> str:
    payload = f"{user_id}.{version}.{int(time.time()) + ttl}"
    sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest()
    return f"{payload}.{base64.urlsafe_b64encode(sig).decode()}"


def read_session(token: str, secret: str) -> tuple[int, str] | None:
    """(user_id, version) for a genuine, unexpired token, otherwise None."""
    try:
        payload, sig = token.rsplit(".", 1)
        good = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest()
        if not same(sig, base64.urlsafe_b64encode(good).decode()):
            return None
        user_id, version, expires = payload.split(".")
        return (int(user_id), version) if int(expires) > time.time() else None
    except ValueError:
        return None
