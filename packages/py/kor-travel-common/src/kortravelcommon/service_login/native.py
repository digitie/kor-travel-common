# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Google Credential Manager ID tokens. Callers must atomically consume the nonce."""

import asyncio
import hmac
import re
import time

import httpx
import jwt

from .google import Identity, verified_identity

_JWKS = "https://www.googleapis.com/oauth2/v3/certs"
_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
_cache: tuple[float, float, dict[str, jwt.PyJWK]] = (0, 0, {})


async def _public_key(kid: str) -> jwt.PyJWK:
    global _cache
    now = time.monotonic()
    updated, until, keys = _cache
    if now >= until or (kid not in keys and now - updated >= 60):
        try:
            async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as http:
                async with asyncio.timeout(6):
                    response = await http.get(_JWKS)
            response.raise_for_status()
            jwks = jwt.PyJWKSet.from_dict(response.json())
            keys = {
                k.key_id: k
                for k in jwks.keys
                if k.key_id
                and k.key_type == "RSA"
                and k.public_key_use in (None, "sig")
                and k.algorithm_name == "RS256"
            }
            if not keys:
                raise ValueError
            control = response.headers.get("cache-control", "")
            age = re.search(r"(?:^|,)\s*max-age=(\d+)", control)
            ttl = min(3600, int(age[1])) if age else 60
            if "no-store" in control or "no-cache" in control:
                ttl = 0
            _cache = now, now + max(0, ttl - int(response.headers.get("age", "0"))), keys
        except (
            ValueError,
            TypeError,
            AttributeError,
            TimeoutError,
            httpx.HTTPError,
            jwt.PyJWTError,
        ):
            raise RuntimeError("Google signing keys unavailable") from None
    if kid not in keys:
        raise ValueError("unknown signing key")
    return keys[kid]


async def verify_google_id_token(id_token: str, *, client_id: str, nonce: str) -> Identity:
    """Use the server's configured web client ID. Never trust an audience from the device."""
    if not client_id or not nonce or not nonce.isascii() or not 1 <= len(id_token) <= 8192:
        raise ValueError("invalid Google sign-in")
    try:
        header = jwt.get_unverified_header(id_token)
        kid = header.get("kid")
        if header.get("alg") != "RS256" or not isinstance(kid, str) or not 1 <= len(kid) <= 128:
            raise ValueError
        key = await _public_key(kid)
        info = jwt.decode(
            id_token,
            key,
            algorithms=["RS256"],
            issuer=_ISSUERS,
            audience=client_id,
            options={"require": ["exp", "iat", "sub", "aud", "iss", "nonce"], "strict_aud": True},
        )
        if not isinstance(info["nonce"], str) or not hmac.compare_digest(info["nonce"], nonce):
            raise ValueError
        return verified_identity(info)
    except (ValueError, TypeError, OverflowError, jwt.PyJWTError):
        raise ValueError("invalid Google sign-in") from None
