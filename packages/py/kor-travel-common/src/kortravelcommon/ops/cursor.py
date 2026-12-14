# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 목록 keyset cursor 코덱(openapi S3, 설계 §4.2).

``<b64url(payload)>.<b64url(HMAC-SHA256(key[kid], b64url(payload)))>``, payload는
``{"v":1,"kind","fp","key","kid"}``. `fp`는 정렬·필터의 지문이라 다른 질의에 재사용하면 거절된다.
키 교체: 새 `kid`로 서명하고 옛 키는 검증만 한 주기 유지한다(`CursorCodec(keys, active_kid)`).
위조·재사용은 `CursorTampered`(HTTP 422 `CURSOR_TAMPERED`)다.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from typing import Any

__all__ = ["CursorCodec", "CursorTampered", "query_fingerprint"]

_MIN_KEY_BYTES = 32
_B64 = re.compile(r"[A-Za-z0-9_-]+")


def _max_cursor_length(kind: str) -> int:
    # 로그는 각각 256자인 상단·마지막 ID 두 개를 담는다. JSON 이스케이프와
    # UTF-8, Base64 확장까지 수용하되 나머지 목록의 기존 상한은 유지한다.
    return 5120 if kind == "ops.logs" else 2048


class CursorTampered(ValueError):
    code = "CURSOR_TAMPERED"
    status = 422


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (binascii.Error, ValueError) as exc:
        raise CursorTampered("cursor 인코딩이 올바르지 않습니다.") from exc


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def query_fingerprint(sort: Any, filters: Mapping[str, Any] | None = None) -> str:
    """정렬·필터(값이 None인 키 제외)의 지문(16 hex)."""
    clean = {k: v for k, v in (filters or {}).items() if v is not None}
    digest = hashlib.sha256(_canonical({"sort": sort, "filters": clean}).encode("utf-8"))
    return digest.hexdigest()[:16]


class CursorCodec:
    def __init__(self, keys: Mapping[str, bytes | str], active_kid: str) -> None:
        if active_kid not in keys:
            raise ValueError("active_kid가 keys에 없습니다.")
        self._keys: dict[str, bytes] = {}
        for kid, key in keys.items():
            raw = key.encode("utf-8") if isinstance(key, str) else bytes(key)
            if len(raw) < _MIN_KEY_BYTES:
                raise ValueError(f"cursor 키는 {_MIN_KEY_BYTES}바이트 이상이어야 합니다.")
            self._keys[kid] = raw
        self._active = active_kid

    def _sign(self, kid: str, payload_b64: str) -> str:
        mac = hmac.new(self._keys[kid], payload_b64.encode("ascii"), hashlib.sha256)
        return _b64e(mac.digest())

    def encode(self, *, kind: str, fingerprint: str, key: Any) -> str:
        payload = {"v": 1, "kind": kind, "fp": fingerprint, "key": key, "kid": self._active}
        payload_b64 = _b64e(_canonical(payload).encode("utf-8"))
        cursor = f"{payload_b64}.{self._sign(self._active, payload_b64)}"
        if kind == "ops.logs" and len(cursor) > _max_cursor_length(kind):
            raise ValueError("로그 커서 크기 초과")
        return cursor

    def decode(self, cursor: str, *, kind: str, fingerprint: str) -> Any:
        """검증된 keyset 값을 돌려준다. 실패는 모두 `CursorTampered`."""
        if not isinstance(cursor, str) or len(cursor) > _max_cursor_length(kind):
            raise CursorTampered("cursor 형식이 올바르지 않습니다.")
        payload_b64, sep, sig = cursor.partition(".")
        if not sep or not payload_b64 or not sig or not _B64.fullmatch(payload_b64 + sig):
            raise CursorTampered("cursor 형식이 올바르지 않습니다.")
        try:
            payload = json.loads(_b64d(payload_b64).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CursorTampered("cursor payload가 올바르지 않습니다.") from exc
        if not isinstance(payload, dict):
            raise CursorTampered("cursor payload가 올바르지 않습니다.")
        kid = payload.get("kid")
        if not isinstance(kid, str) or kid not in self._keys:
            raise CursorTampered("알 수 없는 cursor 키입니다.")
        if not hmac.compare_digest(self._sign(kid, payload_b64), sig):
            raise CursorTampered("cursor 서명이 맞지 않습니다.")
        if payload.get("v") != 1 or payload.get("kind") != kind:
            raise CursorTampered("다른 목록의 cursor입니다.")
        if not hmac.compare_digest(str(payload.get("fp")), fingerprint):
            raise CursorTampered("다른 질의의 cursor입니다.")
        return payload.get("key")
