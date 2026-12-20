# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""앱별 MCP 권한. 저장소에는 TokenRecord만 쓰며 사용자·세션 확인은 앱에 둔다."""

import secrets
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

from .auth import constant_time_equal
from .hash_chain import sha256_hex


@dataclass(frozen=True, slots=True)
class TokenRecord:
    digest: str = field(repr=False)
    scopes: frozenset[str]
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None

    def revoke(self) -> "TokenRecord":
        return self if self.revoked_at else replace(self, revoked_at=datetime.now(UTC))

    def authorize(self, token: str, *, required: str, allowed: frozenset[str]) -> "TokenRecord":
        """최신 행을 잠근 트랜잭션 안에서 호출하고 반환값을 같은 행에 저장한다."""
        if (
            self.revoked_at is not None
            or not isinstance(allowed, (set, frozenset))
            or not isinstance(self.scopes, (set, frozenset))
            or not required
            or required not in allowed
            or required not in self.scopes
            or not constant_time_equal(sha256_hex(token), self.digest)
        ):
            raise PermissionError("access denied")
        return replace(self, last_used_at=datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class IssuedToken:
    plaintext: str = field(repr=False)
    record: TokenRecord


def issue_token(scopes: frozenset[str], *, allowed: frozenset[str]) -> IssuedToken:
    if (
        not isinstance(scopes, (set, frozenset))
        or not isinstance(allowed, (set, frozenset))
        or not scopes
        or not scopes <= allowed
        or any(not isinstance(scope, str) or not scope.strip() for scope in scopes)
    ):
        raise ValueError("invalid scopes")
    token = secrets.token_urlsafe(32)
    return IssuedToken(token, TokenRecord(sha256_hex(token), frozenset(scopes)))
