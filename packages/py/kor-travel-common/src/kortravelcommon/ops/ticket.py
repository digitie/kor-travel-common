# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 WS 1회용 ticket 발급·검증(설계 §5.2, ADR-022 결정 2, ADR-015 인증 프리미티브).

형식: ``kt1.<b64url(payload)>.<b64url(HMAC-SHA256(key, "kt1." + b64url(payload)))>``
(b64url은 padding 없음 — `Sec-WebSocket-Protocol` token 문자 규칙). payload는
``{"v":1,"aud","sub","scopes","iat","exp","nonce","origin"}``를 이 순서·공백 없는 JSON으로
직렬화한다. TS 발급기(`@kor-travel/ui/ops-ticket`)는 같은 바이트를 만든다(공용 벡터 시험).

nonce 1회 사용은 `claim_nonce`가 앱 DB `ops_live_ticket_claim`에 `ON CONFLICT DO NOTHING`으로
강제한다(프로세스 간 공유). 키는 BFF와 API가 공유하는 앱 비밀(32바이트 이상)이다.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

__all__ = [
    "TICKET_PREFIX",
    "TICKET_TTL_SECONDS",
    "TicketClaims",
    "TicketError",
    "TicketExpired",
    "TicketInvalid",
    "issue_ticket",
    "verify_ticket",
]

TICKET_PREFIX = "kt1"
TICKET_TTL_SECONDS = 30
CLOCK_SKEW_SECONDS = 5
MAX_TICKET_LIFETIME_SECONDS = 60
MAX_TICKET_LENGTH = 2048
MIN_KEY_BYTES = 32


class TicketError(Exception):
    """ticket 거절. `close_code`는 WS close code(설계 §5.8)."""

    close_code = 4401


class TicketInvalid(TicketError):
    close_code = 4401


class TicketExpired(TicketError):
    close_code = 4408


@dataclass(frozen=True)
class TicketClaims:
    sub: str
    scopes: tuple[str, ...]
    aud: str
    origin: str
    nonce: str
    iat: int
    exp: int


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    if not text or any(c not in _B64_ALPHABET for c in text):
        raise TicketInvalid("ticket 인코딩이 올바르지 않습니다.")
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (binascii.Error, ValueError) as exc:
        raise TicketInvalid("ticket 인코딩이 올바르지 않습니다.") from exc


_B64_ALPHABET = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")


def _key_bytes(key: bytes | str) -> bytes:
    raw = key.encode("utf-8") if isinstance(key, str) else bytes(key)
    if len(raw) < MIN_KEY_BYTES:
        raise ValueError(f"ticket 키는 {MIN_KEY_BYTES}바이트 이상이어야 합니다.")
    return raw


def _sign(key: bytes, payload_b64: str) -> str:
    message = f"{TICKET_PREFIX}.{payload_b64}".encode("ascii")
    return _b64e(hmac.new(key, message, hashlib.sha256).digest())


def issue_ticket(
    key: bytes | str,
    *,
    aud: str,
    sub: str,
    scopes: Sequence[str],
    origin: str,
    now: int | None = None,
    nonce: str | None = None,
    ttl_seconds: int = TICKET_TTL_SECONDS,
) -> str:
    """ticket을 발급한다. 세션을 가진 쪽(BFF 또는 API)이 부른다."""
    if not 0 < ttl_seconds <= MAX_TICKET_LIFETIME_SECONDS:
        raise ValueError("ticket TTL은 1~60초다.")
    iat = int(time.time()) if now is None else int(now)
    payload: dict[str, Any] = {
        "v": 1,
        "aud": aud,
        "sub": sub,
        "scopes": list(scopes),
        "iat": iat,
        "exp": iat + ttl_seconds,
        "nonce": nonce if nonce is not None else _b64e(secrets.token_bytes(16)),
        "origin": origin,
    }
    payload_b64 = _b64e(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    return f"{TICKET_PREFIX}.{payload_b64}.{_sign(_key_bytes(key), payload_b64)}"


def verify_ticket(
    ticket: str,
    keys: bytes | str | Sequence[bytes | str],
    *,
    aud: str,
    origin: str,
    now: float | None = None,
) -> TicketClaims:
    """서명·`aud`·`exp`·`origin`을 확인한다. nonce 1회 사용은 호출자가 `claim_nonce`로 강제한다.

    `keys`에 여러 키를 주면 어느 하나로 맞으면 통과한다(키 교체 기간).
    """
    if not isinstance(ticket, str) or len(ticket) > MAX_TICKET_LENGTH:
        raise TicketInvalid("ticket 형식이 올바르지 않습니다.")
    parts = ticket.split(".")
    if len(parts) != 3 or parts[0] != TICKET_PREFIX:
        raise TicketInvalid("ticket 형식이 올바르지 않습니다.")
    _, payload_b64, sig_b64 = parts
    _b64d(payload_b64)  # 알파벳 검사(비 ASCII는 서명 계산 전에 거절)
    _b64d(sig_b64)
    key_list = [keys] if isinstance(keys, (bytes, str)) else list(keys)
    if not key_list:
        raise ValueError("검증 키가 없습니다.")
    if not any(
        hmac.compare_digest(_sign(_key_bytes(k), payload_b64), sig_b64) for k in key_list
    ):
        raise TicketInvalid("ticket 서명이 맞지 않습니다.")
    try:
        payload = json.loads(_b64d(payload_b64).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TicketInvalid("ticket payload가 올바르지 않습니다.") from exc
    if not isinstance(payload, dict) or payload.get("v") != 1:
        raise TicketInvalid("ticket 버전이 올바르지 않습니다.")
    try:
        sub = payload["sub"]
        scopes = payload["scopes"]
        iat = payload["iat"]
        exp = payload["exp"]
        nonce = payload["nonce"]
        t_aud = payload["aud"]
        t_origin = payload["origin"]
    except KeyError as exc:
        raise TicketInvalid("ticket 필드가 없습니다.") from exc
    if (
        not isinstance(sub, str)
        or not sub
        or not isinstance(scopes, list)
        or not all(isinstance(s, str) for s in scopes)
        or type(iat) is not int
        or type(exp) is not int
        or not isinstance(nonce, str)
        or len(nonce) < 16
        or not isinstance(t_aud, str)
        or not isinstance(t_origin, str)
    ):
        raise TicketInvalid("ticket 필드 형식이 올바르지 않습니다.")
    if not hmac.compare_digest(t_aud, aud):
        raise TicketInvalid("ticket 대상(aud)이 다릅니다.")
    if not hmac.compare_digest(t_origin, origin):
        raise TicketInvalid("ticket origin이 다릅니다.")
    current = time.time() if now is None else now
    if exp - iat > MAX_TICKET_LIFETIME_SECONDS or iat > current + CLOCK_SKEW_SECONDS:
        raise TicketInvalid("ticket 시각이 올바르지 않습니다.")
    if exp + CLOCK_SKEW_SECONDS < current:
        raise TicketExpired("ticket이 만료됐습니다.")
    return TicketClaims(
        sub=sub, scopes=tuple(scopes), aud=t_aud, origin=t_origin, nonce=nonce, iat=iat, exp=exp
    )


def nonce_digest(nonce: str) -> bytes:
    """claim 표 PK(`nonce_sha256`). 원문 nonce는 저장하지 않는다."""
    return hashlib.sha256(nonce.encode("utf-8")).digest()
