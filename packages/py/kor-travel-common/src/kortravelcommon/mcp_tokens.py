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
    expires_at: datetime | None = None

    def revoke(self) -> "TokenRecord":
        return self if self.revoked_at else replace(self, revoked_at=datetime.now(UTC))

    def authorize(self, token: str, *, required: str, allowed: frozenset[str]) -> "TokenRecord":
        """최신 행을 잠근 트랜잭션 안에서 호출하고 반환값을 같은 행에 저장한다."""
        now = datetime.now(UTC)
        if (
            self.revoked_at is not None
            or (
                self.expires_at is not None
                and (self.expires_at.utcoffset() is None or self.expires_at <= now)
            )
            or not isinstance(allowed, (set, frozenset))
            or not isinstance(self.scopes, (set, frozenset))
            or not required
            or required not in allowed
            or required not in self.scopes
            or not constant_time_equal(sha256_hex(token), self.digest)
        ):
            raise PermissionError("access denied")
        return replace(self, last_used_at=now)


@dataclass(frozen=True, slots=True)
class IssuedToken:
    plaintext: str = field(repr=False)
    record: TokenRecord


def issue_token(
    scopes: frozenset[str], *, allowed: frozenset[str], expires_at: datetime | None = None
) -> IssuedToken:
    if expires_at is not None and (
        expires_at.utcoffset() is None or expires_at <= datetime.now(UTC)
    ):
        raise ValueError("invalid expiry")
    if (
        not isinstance(scopes, (set, frozenset))
        or not isinstance(allowed, (set, frozenset))
        or not scopes
        or not scopes <= allowed
        or any(not isinstance(scope, str) or not scope.strip() for scope in scopes)
    ):
        raise ValueError("invalid scopes")
    plaintext = secrets.token_urlsafe(32)
    return IssuedToken(
        plaintext, TokenRecord(sha256_hex(plaintext), frozenset(scopes), expires_at=expires_at)
    )
