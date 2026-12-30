# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import asyncio
import time

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from kortravelcommon.service_login import native


@pytest.fixture(scope="module")
def signing():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def jwks(signing, monkeypatch):
    hits = []

    async def serve(self, request):
        assert str(request.url) == "https://www.googleapis.com/oauth2/v3/certs"
        hits.append(1)
        entry = jwt.algorithms.RSAAlgorithm.to_jwk(signing.public_key(), as_dict=True)
        return httpx.Response(
            200,
            headers={"cache-control": "public, max-age=600"},
            json={"keys": [dict(entry, kid="local", alg="RS256", use="sig")]},
        )

    monkeypatch.setattr(native, "_cache", (0, 0, {}))
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", serve)
    return hits


def verify(signing, **overrides):
    now = int(time.time())
    payload = dict(
        iss="https://accounts.google.com",
        aud="app.example.com",
        sub="example",
        email="user@example.com",
        email_verified=True,
        iat=now,
        exp=now + 120,
        nonce="challenge",
    )
    payload.update(overrides)
    signed = jwt.encode(payload, signing, algorithm="RS256", headers={"kid": "local"})
    return asyncio.run(
        native.verify_google_id_token(signed, client_id="app.example.com", nonce="challenge")
    )


def test_signed_identity(signing, jwks):
    assert verify(signing).verified_email == "user@example.com"
    assert verify(signing, iss="accounts.google.com").sub == "example"
    assert jwks == [1]


@pytest.mark.parametrize(
    "claims",
    [
        dict(exp=1),
        dict(iss="https://example.com"),
        dict(aud="another.example.com"),
        dict(aud=["app.example.com", "other"]),
        dict(nonce="different"),
        dict(email_verified=False),
        dict(iat=9999999999),
        dict(sub=""),
    ],
)
def test_reject_invalid_claim(signing, jwks, claims):
    with pytest.raises(ValueError):
        verify(signing, **claims)


def test_wrong_signer(jwks):
    with pytest.raises(ValueError):
        verify(rsa.generate_private_key(public_exponent=65537, key_size=2048))


def test_unavailable(signing, monkeypatch):
    async def fail(self, request):
        return httpx.Response(503)

    monkeypatch.setattr(native, "_cache", (0, 0, {}))
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", fail)
    with pytest.raises(RuntimeError):
        verify(signing)
