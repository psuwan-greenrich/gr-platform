import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa

from app.core.config import get_settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, Exception):
        return False


def hash_token(raw_token: str) -> str:
    """Return hex SHA-256 digest of a refresh token or API key."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    """Constant-time string comparison."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a URL-safe random token."""
    return secrets.token_urlsafe(nbytes)


def _normalize_pem(pem: str) -> bytes:
    return pem.replace("\\n", "\n").strip().encode("utf-8")


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def create_access_token(
    *,
    subject: str,
    username: str,
    roles: list[str],
    permissions: list[str],
    site_ids: list[str] | None,
    is_superuser: bool = False,
) -> str:
    """Mint a signed access JWT (EdDSA or RS256)."""
    settings = get_settings()
    if not settings.jwt_private_key_pem:
        raise RuntimeError("JWT_PRIVATE_KEY_PEM is not configured")

    now = datetime.now(UTC)
    exp = now + timedelta(seconds=settings.jwt_access_ttl_seconds)
    payload: dict[str, Any] = {
        "sub": subject,
        "username": username,
        "roles": roles,
        "permissions": permissions,
        "site_ids": site_ids,
        "is_superuser": is_superuser,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": secrets.token_hex(12),
    }
    private_key = serialization.load_pem_private_key(
        _normalize_pem(settings.jwt_private_key_pem),
        password=None,
    )
    return jwt.encode(
        payload,
        private_key,  # type: ignore[arg-type]
        algorithm=settings.jwt_algorithm,
        headers={"kid": settings.jwt_key_id},
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify and decode an access JWT."""
    settings = get_settings()
    if not settings.jwt_public_key_pem:
        raise RuntimeError("JWT_PUBLIC_KEY_PEM is not configured")

    public_key = serialization.load_pem_public_key(
        _normalize_pem(settings.jwt_public_key_pem)
    )
    decoded: dict[str, Any] = jwt.decode(
        token,
        public_key,  # type: ignore[arg-type]
        algorithms=[settings.jwt_algorithm],
    )
    return decoded


def get_jwks() -> dict[str, list[dict[str, str]]]:
    """Return JWK Set containing the configured public key."""
    settings = get_settings()
    if not settings.jwt_public_key_pem:
        return {"keys": []}

    public_key = serialization.load_pem_public_key(
        _normalize_pem(settings.jwt_public_key_pem)
    )
    if isinstance(public_key, ed25519.Ed25519PublicKey):
        raw = public_key.public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        return {
            "keys": [
                {
                    "kty": "OKP",
                    "crv": "Ed25519",
                    "alg": "EdDSA",
                    "use": "sig",
                    "kid": settings.jwt_key_id,
                    "x": _b64url(raw),
                }
            ]
        }
    if isinstance(public_key, rsa.RSAPublicKey):
        numbers = public_key.public_numbers()
        n_bytes = numbers.n.to_bytes((numbers.n.bit_length() + 7) // 8, "big")
        e_bytes = numbers.e.to_bytes((numbers.e.bit_length() + 7) // 8, "big")
        return {
            "keys": [
                {
                    "kty": "RSA",
                    "alg": "RS256",
                    "use": "sig",
                    "kid": settings.jwt_key_id,
                    "n": _b64url(n_bytes),
                    "e": _b64url(e_bytes),
                }
            ]
        }
    return {"keys": []}
