# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""비밀번호·검증 키 교체. 앱이 저장소, 해시 생성·검증, 인증된 행위자를 제공한다."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol

from .auth import constant_time_equal

Kind = Literal["password", "key"]


@dataclass(frozen=True, slots=True)
class Audit:
    actor: str
    kind: Kind
    version: int
    outcome: Literal["success", "failure"]
    at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class Credential:
    version: int
    active: str = field(repr=False)
    previous: str | None = field(default=None, repr=False)
    expires_at: datetime | None = None


class Store(Protocol):
    """자격 하나에 바인딩한다. 키는 저장 시 암호화하고 이전 키 만료 시 제거한다."""

    def read(self) -> Credential:
        """캐시 없이 최신 커밋을 읽는다."""
        ...

    def commit(self, expected: int, value: Credential, audit: Audit) -> bool:
        """한 트랜잭션으로 버전 조건부 변경과 감사를 저장한다. 충돌 시 False, 예외 시 롤백."""
        ...

    def rejected(self, audit: Audit) -> None:
        """실패 감사는 별도 트랜잭션에 기록한다."""
        ...


def verification_keys(store: Store) -> tuple[str, ...]:
    """검증 전용. 서명에는 read().active만 사용한다."""
    value = store.read()
    if value.previous and value.expires_at and datetime.now(UTC) < value.expires_at:
        return value.active, value.previous
    return (value.active,)


class RotationError(Exception):
    """자격 값이나 저장소 예외를 포함하지 않는 오류 코드."""


def _rotate(
    store: Store, actor: str, kind: Kind, expected: int, prepare: Callable[[Credential], Credential]
) -> None:
    code = "storage_failed"
    try:
        old = store.read()
        if expected != old.version:
            raise RotationError("conflict")
        updated = prepare(old)
        if store.commit(expected, updated, Audit(actor, kind, updated.version, "success")):
            return
        code = "conflict"
    except RotationError as exc:
        if str(exc) in {
            "conflict",
            "invalid_credentials",
            "invalid_password",
            "invalid_hash",
            "invalid_key",
        }:
            code = str(exc)
    except Exception:
        code = "storage_failed"
    try:
        store.rejected(Audit(actor, kind, expected, "failure"))
    except Exception:
        raise RotationError("audit_failed") from None
    raise RotationError(code)


def change_password(
    store: Store,
    *,
    actor: str,
    expected: int,
    current: str,
    new: str,
    verify: Callable[[str, str], bool],
    encode: Callable[[str], str],
) -> None:
    """verify(평문, 저장 해시). 세션은 유지하고 로그인마다 store.read()를 호출한다."""

    def prepare(old: Credential) -> Credential:
        if not verify(current, old.active):
            raise RotationError("invalid_credentials")
        if (
            len(new) < 12
            or not new.strip()
            or any(c in new for c in "\x00\r\n")
            or constant_time_equal(new.encode(), current.encode())
        ):
            raise RotationError("invalid_password")
        digest = encode(new)
        if (
            not digest
            or digest == new
            or any(c in digest for c in "\x00\r\n")
            or not verify(new, digest)
            or verify(current, digest)
        ):
            raise RotationError("invalid_hash")
        return Credential(old.version + 1, digest)

    _rotate(store, actor, "password", expected, prepare)


def rotate_key(
    store: Store,
    *,
    actor: str,
    expected: int,
    new: str,
    validate: Callable[[str], bool],
    grace: timedelta = timedelta(),
    compromised: bool = False,
) -> None:
    """앱이 관리자 재인증 후 호출한다. 유출 의심 시 모든 이전 키를 즉시 제외한다."""

    def prepare(old: Credential) -> Credential:
        if (
            grace < timedelta()
            or not new.strip()
            or new in (old.active, old.previous)
            or not validate(new)
        ):
            raise RotationError("invalid_key")
        if grace and not compromised:
            return Credential(old.version + 1, new, old.active, datetime.now(UTC) + grace)
        return Credential(old.version + 1, new)

    _rotate(store, actor, "key", expected, prepare)
