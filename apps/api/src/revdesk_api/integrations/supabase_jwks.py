"""Supabase JWKS discovery client with TTL caching and single-flight rotation refresh."""

import asyncio
import time
from typing import Any

import httpx
import jwt


class JWKSUnavailableError(Exception):
    """Raised when JWKS keys cannot be retrieved or parsed."""


class SupabaseJWKSClient:
    """Fetches, caches, and refreshes asymmetric public signing keys from Supabase JWKS."""

    def __init__(
        self,
        *,
        jwks_url: str,
        cache_ttl_seconds: int = 300,
        refresh_cooldown_seconds: int = 30,
        timeout_seconds: float = 5.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._jwks_url = jwks_url
        self._cache_ttl_seconds = cache_ttl_seconds
        self._refresh_cooldown_seconds = refresh_cooldown_seconds
        self._timeout_seconds = timeout_seconds
        self._external_client = http_client

        self._lock = asyncio.Lock()
        self._keys_by_kid: dict[str, jwt.PyJWK] = {}
        self._fetched_at: float | None = None
        self._last_forced_refresh_at: float | None = None

    def _is_cache_fresh(self, now: float) -> bool:
        if self._fetched_at is None or not self._keys_by_kid:
            return False
        return (now - self._fetched_at) < self._cache_ttl_seconds

    async def get_signing_key(self, kid: str) -> jwt.PyJWK | None:
        """Return the signing key for ``kid``, refreshing once on unknown key rotation."""
        now = time.monotonic()
        if self._is_cache_fresh(now):
            cached = self._keys_by_kid.get(kid)
            if cached is not None:
                return cached

        async with self._lock:
            now = time.monotonic()
            if not self._is_cache_fresh(now):
                await self._refresh_keys(now=now, forced=False)
                matched = self._keys_by_kid.get(kid)
                if matched is not None:
                    return matched

            matched = self._keys_by_kid.get(kid)
            if matched is not None:
                return matched

            # Support signing-key rotation by refreshing once when an unknown kid arrives.
            can_force_refresh = (
                self._last_forced_refresh_at is None
                or (now - self._last_forced_refresh_at) >= self._refresh_cooldown_seconds
            )
            if can_force_refresh:
                await self._refresh_keys(now=now, forced=True)
                return self._keys_by_kid.get(kid)

            return None

    async def _refresh_keys(self, *, now: float, forced: bool) -> None:
        payload = await self._fetch_jwks_json()
        raw_keys = payload.get("keys")
        if not isinstance(raw_keys, list) or not raw_keys:
            raise JWKSUnavailableError("JWKS endpoint returned no signing keys")

        try:
            key_set = jwt.PyJWKSet.from_dict({"keys": raw_keys})
        except Exception as exc:
            raise JWKSUnavailableError("Failed to parse JWKS payload") from exc

        parsed_by_kid: dict[str, jwt.PyJWK] = {}
        for item in key_set.keys:
            if item.key_id:
                parsed_by_kid[item.key_id] = item

        if not parsed_by_kid:
            raise JWKSUnavailableError("JWKS payload contained no keys with kid")

        self._keys_by_kid = parsed_by_kid
        self._fetched_at = now
        if forced:
            self._last_forced_refresh_at = now

    async def _fetch_jwks_json(self) -> dict[str, Any]:
        try:
            if self._external_client is not None:
                response = await self._external_client.get(
                    self._jwks_url,
                    timeout=self._timeout_seconds,
                )
            else:
                async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                    response = await client.get(self._jwks_url)
            response.raise_for_status()
            data = response.json()
        except Exception as exc:
            raise JWKSUnavailableError("Failed to fetch JWKS keys") from exc

        if not isinstance(data, dict):
            raise JWKSUnavailableError("JWKS response was not a JSON object")
        return data
