"""Unit tests for Supabase JWT verification, JWKS caching, rotation, and HS256 rules."""

import json
import time
from typing import Any
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from revdesk_api.core.config import Settings
from revdesk_api.core.exceptions import AppError
from revdesk_api.core.security import JwtVerifier
from revdesk_api.integrations.supabase_jwks import SupabaseJWKSClient


def _rsa_keypair_and_jwk(kid: str) -> tuple[rsa.RSAPrivateKey, dict[str, Any]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk_dict: dict[str, Any] = json.loads(
        jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key())
    )
    jwk_dict["kid"] = kid
    jwk_dict["alg"] = "RS256"
    jwk_dict["use"] = "sig"
    return private_key, jwk_dict


def _ec_keypair_and_jwk(kid: str) -> tuple[ec.EllipticCurvePrivateKey, dict[str, Any]]:
    private_key = ec.generate_private_key(ec.SECP256R1())
    jwk_dict: dict[str, Any] = json.loads(
        jwt.algorithms.ECAlgorithm.to_jwk(private_key.public_key())
    )
    jwk_dict["kid"] = kid
    jwk_dict["alg"] = "ES256"
    jwk_dict["use"] = "sig"
    return private_key, jwk_dict


def _build_claims(
    *,
    sub: str | None = None,
    iss: str = "https://project.supabase.co/auth/v1",
    aud: str = "authenticated",
    exp_offset: int = 300,
    nbf_offset: int | None = None,
    email: str | None = "user@example.test",
    email_verified: bool | None = True,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": iss,
        "aud": aud,
        "exp": now + exp_offset,
        "iat": now,
    }
    if sub is not None:
        claims["sub"] = sub
    if nbf_offset is not None:
        claims["nbf"] = now + nbf_offset
    if email is not None:
        claims["email"] = email
    if email_verified is not None:
        claims["email_verified"] = email_verified
    if extra:
        claims.update(extra)
    return claims


def _base_settings(**overrides: Any) -> Settings:
    params: dict[str, Any] = {
        "_env_file": None,
        "app_env": "test",
        "supabase_url": "https://project.supabase.co",
        "supabase_jwks_url": "https://project.supabase.co/auth/v1/.well-known/jwks.json",
        "supabase_jwt_audience": "authenticated",
        "supabase_jwt_algorithms": "ES256,RS256",
    }
    params.update(overrides)
    return Settings(**params)


async def test_valid_asymmetric_jwt_is_accepted_and_ignores_metadata_roles() -> None:
    """Valid ES256/RS256 tokens verify cleanly and never trust user_metadata roles."""
    priv, jwk = _ec_keypair_and_jwk("kid-es-1")
    user_id = str(uuid4())
    token = jwt.encode(
        _build_claims(
            sub=user_id,
            email="Alice@Example.Test",
            extra={
                "user_metadata": {"role": "owner", "workspace_role": "admin"},
                "session_id": "sess-1",
            },
        ),
        priv,
        algorithm="ES256",
        headers={"kid": "kid-es-1"},
    )

    fetch_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal fetch_count
        fetch_count += 1
        return httpx.Response(200, json={"keys": [jwk]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        jwks_client = SupabaseJWKSClient(
            jwks_url="https://project.supabase.co/auth/v1/.well-known/jwks.json",
            http_client=client,
        )
        verifier = JwtVerifier(_base_settings(), jwks_client=jwks_client)

        principal = await verifier.verify_token(token)
        # Second call uses cached JWKS without another HTTP request.
        await verifier.verify_token(token)

    assert fetch_count == 1
    assert str(principal.user_id) == user_id
    assert principal.email == "alice@example.test"
    assert principal.email_verified is True
    assert principal.session_id == "sess-1"
    assert "role" not in type(principal).model_fields


async def test_user_metadata_email_verified_and_missing_claims_fail_closed() -> None:
    """user_metadata.email_verified=true and omitted claims never mark principal verified."""
    priv, jwk = _ec_keypair_and_jwk("kid-es-meta")
    spoofed_token = jwt.encode(
        _build_claims(
            sub=str(uuid4()),
            email="spoof@example.com",
            email_verified=None,
            extra={
                "user_metadata": {
                    "email_verified": True,
                    "display_name": "Spoof Attempt",
                    "role": "owner",
                },
            },
        ),
        priv,
        algorithm="ES256",
        headers={"kid": "kid-es-meta"},
    )
    missing_claim_token = jwt.encode(
        _build_claims(sub=str(uuid4()), email="plain@example.com", email_verified=None),
        priv,
        algorithm="ES256",
        headers={"kid": "kid-es-meta"},
    )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"keys": [jwk]}))
    ) as client:
        jwks_client = SupabaseJWKSClient(
            jwks_url="https://project.supabase.co/auth/v1/.well-known/jwks.json",
            http_client=client,
        )
        verifier = JwtVerifier(_base_settings(), jwks_client=jwks_client)

        spoofed_principal = await verifier.verify_token(spoofed_token)
        missing_principal = await verifier.verify_token(missing_claim_token)

    assert spoofed_principal.email_verified is False
    assert missing_principal.email_verified is False
    assert spoofed_principal.claims["user_metadata"]["display_name"] == "Spoof Attempt"


@pytest.mark.parametrize(
    ("case", "claims_overrides"),
    [
        ("expired", {"exp_offset": -30}),
        ("future_nbf", {"nbf_offset": 120}),
        ("wrong_issuer", {"iss": "https://evil.example.test/auth/v1"}),
        ("wrong_audience", {"aud": "anon"}),
        ("missing_subject", {"sub": None}),
        ("non_uuid_subject", {"sub": "not-a-uuid"}),
    ],
)
async def test_invalid_claims_are_rejected_with_401(
    case: str,
    claims_overrides: dict[str, Any],
) -> None:
    """Expired, premature, wrong-issuer, wrong-audience, and bad-subject tokens return 401."""
    priv, jwk = _rsa_keypair_and_jwk("kid-1")
    claims_kwargs: dict[str, Any] = {"sub": str(uuid4())}
    claims_kwargs.update(claims_overrides)
    token = jwt.encode(
        _build_claims(**claims_kwargs),
        priv,
        algorithm="RS256",
        headers={"kid": "kid-1"},
    )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"keys": [jwk]}))
    ) as client:
        jwks_client = SupabaseJWKSClient(
            jwks_url="https://project.supabase.co/auth/v1/.well-known/jwks.json",
            http_client=client,
        )
        verifier = JwtVerifier(_base_settings(), jwks_client=jwks_client)

        with pytest.raises(AppError) as exc_info:
            await verifier.verify_token(token)

    assert exc_info.value.status_code == 401, case


async def test_invalid_signature_and_unknown_kid_rejected() -> None:
    """Tampered signature and unknown signing key ID are rejected with 401."""
    priv1, jwk1 = _rsa_keypair_and_jwk("kid-1")
    priv2, _ = _rsa_keypair_and_jwk("kid-unknown")

    bad_sig_token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        priv2,
        algorithm="RS256",
        headers={"kid": "kid-1"},
    )
    unknown_kid_token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        priv2,
        algorithm="RS256",
        headers={"kid": "kid-unknown"},
    )
    valid_token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        priv1,
        algorithm="RS256",
        headers={"kid": "kid-1"},
    )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"keys": [jwk1]}))
    ) as client:
        jwks_client = SupabaseJWKSClient(
            jwks_url="https://project.supabase.co/auth/v1/.well-known/jwks.json",
            refresh_cooldown_seconds=60,
            http_client=client,
        )
        verifier = JwtVerifier(_base_settings(), jwks_client=jwks_client)
        await verifier.verify_token(valid_token)

        with pytest.raises(AppError) as bad_sig_exc:
            await verifier.verify_token(bad_sig_token)
        assert bad_sig_exc.value.status_code == 401

        with pytest.raises(AppError) as unknown_exc:
            await verifier.verify_token(unknown_kid_token)
        assert unknown_exc.value.status_code == 401


async def test_jwks_refreshes_once_on_key_rotation_and_respects_cooldown() -> None:
    """Unknown kid triggers one JWKS refresh for key rotation; cooldown prevents flooding."""
    priv1, jwk1 = _rsa_keypair_and_jwk("kid-old")
    priv2, jwk2 = _rsa_keypair_and_jwk("kid-new")

    old_token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        priv1,
        algorithm="RS256",
        headers={"kid": "kid-old"},
    )
    rotated_token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        priv2,
        algorithm="RS256",
        headers={"kid": "kid-new"},
    )
    attacker_token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        priv2,
        algorithm="RS256",
        headers={"kid": "kid-nonexistent"},
    )

    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        keys = [jwk1] if calls == 1 else [jwk1, jwk2]
        return httpx.Response(200, json={"keys": keys})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        jwks_client = SupabaseJWKSClient(
            jwks_url="https://project.supabase.co/auth/v1/.well-known/jwks.json",
            refresh_cooldown_seconds=60,
            http_client=client,
        )
        verifier = JwtVerifier(_base_settings(), jwks_client=jwks_client)

        await verifier.verify_token(old_token)
        assert calls == 1

        # Rotated kid triggers exactly one forced refresh and succeeds.
        await verifier.verify_token(rotated_token)
        assert calls == 2

        # Subsequent unknown kid within cooldown does not hammer JWKS endpoint.
        with pytest.raises(AppError) as exc:
            await verifier.verify_token(attacker_token)
        assert exc.value.status_code == 401
        assert calls == 2


async def test_unsupported_algorithm_and_alg_confusion_rejected() -> None:
    """alg=none and HS256 tokens are rejected when only asymmetric algorithms are allowed."""
    _, jwk = _rsa_keypair_and_jwk("kid-1")
    hs256_token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        "some-secret-at-least-32-bytes-long-1234",
        algorithm="HS256",
    )
    none_token = jwt.encode(_build_claims(sub=str(uuid4())), key="", algorithm="none")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"keys": [jwk]}))
    ) as client:
        jwks_client = SupabaseJWKSClient(
            jwks_url="https://project.supabase.co/auth/v1/.well-known/jwks.json",
            http_client=client,
        )
        verifier = JwtVerifier(_base_settings(), jwks_client=jwks_client)

        for bad_token in (hs256_token, none_token):
            with pytest.raises(AppError) as exc:
                await verifier.verify_token(bad_token)
            assert exc.value.status_code == 401


async def test_hs256_requires_explicit_config_and_dedicated_secret() -> None:
    """HS256 uses SUPABASE_JWT_SECRET only when explicitly allowed, never SUPABASE_SECRET_KEY."""
    dedicated_secret = "dedicated-jwt-secret-at-least-32-bytes"
    service_secret = "supabase-service-role-secret-never-jwt"

    settings = _base_settings(
        supabase_jwt_algorithms="HS256",
        supabase_jwt_secret=dedicated_secret,
        supabase_secret_key=service_secret,
    )
    verifier = JwtVerifier(settings)

    valid_hs_token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        dedicated_secret,
        algorithm="HS256",
    )
    wrong_secret_token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        service_secret,
        algorithm="HS256",
    )

    principal = await verifier.verify_token(valid_hs_token)
    assert principal.email == "user@example.test"

    with pytest.raises(AppError) as exc:
        await verifier.verify_token(wrong_secret_token)
    assert exc.value.status_code == 401


async def test_unavailable_jwks_fails_closed_with_503() -> None:
    """If JWKS discovery fails, verification fails closed with 503."""
    priv, _ = _rsa_keypair_and_jwk("kid-1")
    token = jwt.encode(
        _build_claims(sub=str(uuid4())),
        priv,
        algorithm="RS256",
        headers={"kid": "kid-1"},
    )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(503, json={"error": "down"}))
    ) as client:
        jwks_client = SupabaseJWKSClient(
            jwks_url="https://project.supabase.co/auth/v1/.well-known/jwks.json",
            http_client=client,
        )
        verifier = JwtVerifier(_base_settings(), jwks_client=jwks_client)

        with pytest.raises(AppError) as exc:
            await verifier.verify_token(token)
        assert exc.value.status_code == 503
