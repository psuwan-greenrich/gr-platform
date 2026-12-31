from uuid import uuid4

import pytest
from fastapi import HTTPException
from httpx import AsyncClient

from app.core.security import (
    create_access_token,
    decode_access_token,
    get_jwks,
    hash_password,
    verify_password,
)
from app.modules.auth.deps import Principal, require_site_access


def test_argon2id_hash_and_verify() -> None:
    pw = "SuperSecret!123"
    hashed = hash_password(pw)
    assert hashed.startswith("$argon2id$")
    assert verify_password(pw, hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_eddsa_jwt_roundtrip_and_jwks() -> None:
    site_id = str(uuid4())
    token = create_access_token(
        subject="user-123",
        username="alice",
        roles=["operator"],
        permissions=["platform:site:read", "platform:control:send"],
        site_ids=[site_id],
        is_superuser=False,
    )
    claims = decode_access_token(token)
    assert claims["sub"] == "user-123"
    assert claims["username"] == "alice"
    assert claims["roles"] == ["operator"]
    assert claims["site_ids"] == [site_id]

    jwks = get_jwks()
    assert len(jwks["keys"]) == 1
    jwk = jwks["keys"][0]
    assert jwk["kty"] == "OKP"
    assert jwk["crv"] == "Ed25519"
    assert jwk["alg"] == "EdDSA"


async def test_jwks_endpoint(client: AsyncClient) -> None:
    resp = await client.get("/.well-known/jwks.json")
    assert resp.status_code == 200
    data = resp.json()
    assert "keys" in data
    assert len(data["keys"]) == 1


async def test_auth_me_requires_token(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401
    assert resp.headers["content-type"].startswith("application/problem+json")


async def test_auth_me_with_bearer_jwt(client: AsyncClient) -> None:
    site_id = str(uuid4())
    token = create_access_token(
        subject="user-456",
        username="bob",
        roles=["viewer"],
        permissions=["platform:site:read"],
        site_ids=[site_id],
    )
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == "user-456"
    assert body["username"] == "bob"
    assert body["roles"] == ["viewer"]
    assert body["site_ids"] == [site_id]


async def test_missing_permission_returns_403(client: AsyncClient) -> None:
    token = create_access_token(
        subject="user-789",
        username="viewer1",
        roles=["viewer"],
        permissions=["platform:site:read"],
        site_ids=[],
    )
    resp = await client.get(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


def test_site_scope_returns_404_outside_scope() -> None:
    allowed_site = uuid4()
    other_site = uuid4()
    principal = Principal(
        actor_type="user",
        actor_id="u1",
        username="op1",
        roles={"operator"},
        permissions={"platform:site:read"},
        site_ids={allowed_site},
    )
    require_site_access(principal, allowed_site)
    with pytest.raises(HTTPException) as exc_info:
        require_site_access(principal, other_site)
    assert exc_info.value.status_code == 404
