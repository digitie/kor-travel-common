# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Google authorization code and identity primitives shared by consumer applications."""

import base64
import hashlib
import hmac
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def derive_verifier(secret: str, state: str, *, namespace: str) -> str:
    if not secret or not state or not namespace:
        raise ValueError("missing PKCE input")
    return _b64(hmac.digest(secret.encode(), f"{namespace}:{state}".encode(), "sha256"))


def challenge(verifier: str) -> str:
    return _b64(hashlib.sha256(verifier.encode()).digest())


def authorization_url(*, client_id: str, redirect_uri: str, state: str, verifier: str) -> str:
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email",
            "state": state,
            "code_challenge": challenge(verifier),
            "code_challenge_method": "S256",
        }
    )


@dataclass(frozen=True, slots=True, repr=False)
class Identity:
    sub: str
    verified_email: str


def verified_identity(info: Mapping[str, Any]) -> Identity:
    from email_validator import validate_email

    sub = info.get("sub")
    email = info.get("email")
    if (
        not isinstance(sub, str)
        or not re.fullmatch(r"[!-~]{1,255}", sub)
        or info.get("email_verified") is not True
        or not isinstance(email, str)
        or len(email) > 254
        or email != email.strip()
    ):
        raise ValueError("invalid Google identity")
    try:
        normalized = validate_email(email, check_deliverability=False).normalized
    except ValueError:
        raise ValueError("invalid Google identity") from None
    if len(normalized) > 254:
        raise ValueError("invalid Google identity")
    return Identity(sub, normalized)


async def exchange_userinfo(
    *,
    client: httpx.AsyncClient,
    code: str,
    verifier: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
) -> dict[str, Any]:
    key = client_secret
    response = await client.post(
        "https://oauth2.googleapis.com/token",
        follow_redirects=False,
        data={
            "client_id": client_id,
            "client_secret": key,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": verifier,
        },
    )
    if response.status_code != 200:
        raise ValueError("Google token exchange rejected")
    tokens = response.json()
    bearer = tokens.get("access_token") if isinstance(tokens, dict) else None
    if not isinstance(bearer, str) or not re.fullmatch("[!-~]+", bearer):
        raise ValueError("invalid Google token response")
    response = await client.get(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": f"Bearer {bearer}"},
        follow_redirects=False,
    )
    if response.status_code != 200:
        raise ValueError("Google userinfo rejected")
    info = response.json()
    if not isinstance(info, dict):
        raise ValueError("invalid Google userinfo response")
    return info
