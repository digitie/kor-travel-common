# SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-map@b4489a1d7 src/kortravelmap/infra/advisory_lock.py, src/kortravelmap/cli/mutex.py;
#   kor-travel-geo@fa8f1e7b src/kortravelgeo/infra/concurrency.py (GPL-3.0-only);
#   kor-travel-concierge@6944497 backend/ktc/core/database.py (bootstrap xact lock)
# Derived-From: advisory_lock_key, advisory_lock, try_advisory_lock, mutex_lock 키 규약,
#   AdvisoryLockKey.as_int, cross_process_lock
# Modified: 2026-12-17 — 세 앱의 helper를 합치고, unlock 실패(중단된 transaction) 시 rollback 뒤
#   다시 풀고 그래도 실패하면 연결을 폐기해 pool로 lock이 새지 않게 했다.
"""PostgreSQL advisory lock과 CLI mutex(SQLAlchemy asyncio — extra `ops` 또는 `pg`).

여러 프로세스(worker·CLI·Dagster run)가 같은 작업을 동시에 하지 않게 PostgreSQL advisory
lock으로 직렬화한다.

키:
- `advisory_lock_key("import:mois:bulk")` — 문자열을 BLAKE2b 8바이트로 signed int64에 둔다
  (Map과 같은 값). 같은 문자열은 프로세스·플랫폼과 무관하게 같은 정수다.
- `namespaced_lock_key(0x4B470010, resource)` — 상위 32비트 namespace + 하위 32비트 CRC32
  (Geo와 같은 값). 앱 안에서 작업 종류를 enum으로 관리할 때 쓴다.
- `mutex_key("import", provider, dataset)` → `"import:provider:dataset"`(Map CLI 규약).

잠금 종류:
- session-level(`advisory_lock`·`try_advisory_lock`): commit/rollback으로 풀리지 않는다.
  잡은 연결에서 풀어야 하므로 **연결 하나에 고정된** `AsyncConnection`·`AsyncSession`을 준다.
  풀기에 실패하면(본문 DB 오류로 transaction이 중단된 경우가 흔하다) rollback 뒤 한 번 더 풀고,
  그래도 실패하면 연결을 폐기(invalidate)한다 — 그대로 pool에 돌아가면 lock을 쥔 연결이 남아
  다음 실행이 영원히 기다린다.
- transaction-level(`xact_advisory_lock`·`try_xact_advisory_lock`): commit/rollback에 풀린다.
  bootstrap·migration처럼 transaction 하나로 끝나는 작업에 쓴다.
- `exclusive(engine, key)`: 전용 AUTOCOMMIT 연결로 잡고 본문 동안 쥔다. 본문은 다른 연결을 쓴다.
  `wait=False`(기본)면 이미 누가 잡고 있을 때 `LockBusy`를 올린다(Geo `cross_process_lock`).

기다리는 잠금(`advisory_lock`, `wait=True`)은 서버의 `lock_timeout`을 따른다. 상한이 필요하면
호출자가 연결에 `lock_timeout`을 건다. advisory lock은 같은 DB 안에서만 유효하다.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import zlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import text

__all__ = [
    "LockBusy",
    "advisory_lock",
    "advisory_lock_key",
    "exclusive",
    "mutex_key",
    "namespaced_lock_key",
    "try_advisory_lock",
    "try_xact_advisory_lock",
    "xact_advisory_lock",
]

logger = logging.getLogger("kortravelcommon.pg_advisory")

_INT64_MIN = -(2**63)
_INT64_MAX = 2**63 - 1

LockKey = str | int


class LockBusy(RuntimeError):
    """다른 세션이 같은 advisory lock을 쥐고 있다(기다리지 않는 잠금)."""

    def __init__(self, key: int, label: str | None = None) -> None:
        self.key = key
        self.label = label or str(key)
        super().__init__(f"이미 실행 중인 작업이 있습니다: {self.label}")


def advisory_lock_key(key: str) -> int:
    """문자열 키 → signed int64(BLAKE2b 8바이트). Map `advisory_lock_key`와 같은 값."""
    if not isinstance(key, str) or not key:
        raise ValueError("lock 키는 비어 있지 않은 문자열이어야 합니다.")
    unsigned = int.from_bytes(hashlib.blake2b(key.encode("utf-8"), digest_size=8).digest(), "big")
    return unsigned - 2**63


def namespaced_lock_key(namespace: int, resource: object | None = None) -> int:
    """`namespace << 32 | crc32(str(resource))`. resource가 None이면 namespace 전체 키(하위 0).

    Geo `AdvisoryLockKey.for_resource`·`global_key`와 같은 값이다. namespace는 0 이상 2^31 미만
    (결과가 양의 int64). CRC32라 서로 다른 resource가 같은 키가 될 수 있다(드물게 불필요한 직렬화).
    """
    if type(namespace) is not int or not 0 <= namespace < 2**31:
        raise ValueError("namespace는 0 이상 2^31 미만의 정수여야 합니다.")
    low = 0 if resource is None else zlib.crc32(str(resource).encode("utf-8")) & 0xFFFF_FFFF
    return (namespace << 32) | low


def mutex_key(command: str, *parts: object) -> str:
    """CLI mutex 문자열 키 `command:part:...`(Map `import:{provider}:{dataset}` 규약)."""
    items = [command, *(str(part) for part in parts)]
    if any(not item for item in items):
        raise ValueError("mutex 키의 각 부분은 비어 있으면 안 됩니다.")
    return ":".join(items)


def _lock_id(key: LockKey) -> int:
    if isinstance(key, bool):
        raise TypeError("lock 키는 문자열이나 정수여야 합니다.")
    if isinstance(key, int):
        if not _INT64_MIN <= key <= _INT64_MAX:
            raise ValueError("정수 lock 키는 int64 범위여야 합니다.")
        return key
    if isinstance(key, str):
        return advisory_lock_key(key)
    raise TypeError("lock 키는 문자열이나 정수여야 합니다.")


async def _scalar(conn: Any, sql: str, lock_id: int) -> Any:
    result = await conn.execute(text(sql), {"lock_id": lock_id})
    return result.scalar()


async def _invalidate(conn: Any) -> None:
    """연결을 pool에 돌려보내지 않고 닫는다(서버가 session lock을 놓는다)."""
    try:
        connection = await conn.connection() if hasattr(conn, "get_bind") else conn
        await connection.invalidate()
    except Exception:  # noqa: BLE001 - 정리 실패는 기록만
        logger.warning("advisory lock 연결 폐기 실패", exc_info=True)


async def _unlock(conn: Any, lock_id: int, *, body_failed: bool) -> None:
    try:
        released = await _scalar(conn, "SELECT pg_advisory_unlock(:lock_id)", lock_id)
    except asyncio.CancelledError:
        # 풀었는지 모른다 — lock을 쥔 채 pool로 돌아가지 않게 연결을 버린다.
        await _invalidate(conn)
        raise
    except Exception as first:
        # 본문의 DB 오류로 transaction이 중단되면 unlock 문도 거부된다. rollback 뒤 한 번 더.
        try:
            await conn.rollback()
            released = await _scalar(conn, "SELECT pg_advisory_unlock(:lock_id)", lock_id)
        except Exception:
            logger.warning("advisory lock %s 해제 실패 — 연결을 폐기한다", lock_id, exc_info=True)
            await _invalidate(conn)
            if body_failed:
                return  # 본문 예외를 가리지 않는다
            raise first from None
    if released is not True:
        logger.warning("advisory lock %s 해제 시 잡혀 있지 않았다", lock_id)


@asynccontextmanager
async def advisory_lock(conn: Any, key: LockKey) -> AsyncIterator[None]:
    """**기다리는** session-level lock(`pg_advisory_lock`). 나갈 때 반드시 푼다."""
    lock_id = _lock_id(key)
    await _scalar(conn, "SELECT pg_advisory_lock(:lock_id)", lock_id)
    body_failed = False
    try:
        yield
    except BaseException:
        body_failed = True
        raise
    finally:
        await _unlock(conn, lock_id, body_failed=body_failed)


@asynccontextmanager
async def try_advisory_lock(conn: Any, key: LockKey) -> AsyncIterator[bool]:
    """**기다리지 않는** session-level lock. 잡았으면 True로 들어가고 나갈 때 푼다."""
    lock_id = _lock_id(key)
    acquired = await _scalar(conn, "SELECT pg_try_advisory_lock(:lock_id)", lock_id) is True
    body_failed = False
    try:
        yield acquired
    except BaseException:
        body_failed = True
        raise
    finally:
        if acquired:
            await _unlock(conn, lock_id, body_failed=body_failed)


async def xact_advisory_lock(conn: Any, key: LockKey) -> None:
    """현재 transaction이 끝날 때까지 쥐는 lock(`pg_advisory_xact_lock`). 기다린다."""
    await _scalar(conn, "SELECT pg_advisory_xact_lock(:lock_id)", _lock_id(key))


async def try_xact_advisory_lock(conn: Any, key: LockKey) -> bool:
    """현재 transaction 동안의 lock을 기다리지 않고 시도한다."""
    return (
        await _scalar(conn, "SELECT pg_try_advisory_xact_lock(:lock_id)", _lock_id(key)) is True
    )


@asynccontextmanager
async def exclusive(
    engine: Any, key: LockKey, *, wait: bool = False, label: str | None = None
) -> AsyncIterator[None]:
    """전용 AUTOCOMMIT 연결로 lock을 쥐고 본문을 실행한다.

    `wait=False`면 이미 잡혀 있을 때 `LockBusy`. 본문 DB 작업은 다른 연결·session으로 한다
    (이 연결은 lock만 쥔다 — transaction이 중단돼 unlock이 거부되는 일이 없다).
    """
    lock_id = _lock_id(key)
    async with engine.connect() as raw:
        conn = await raw.execution_options(isolation_level="AUTOCOMMIT")
        try:
            sql = "SELECT pg_advisory_lock(:lock_id)" if wait else "SELECT pg_try_advisory_lock(:lock_id)"
            acquired = await _scalar(conn, sql, lock_id)
        except BaseException:
            # 기다리는 중 취소되면 서버가 나중에 lock을 줄 수도 있다 — 연결을 버린다.
            await _invalidate(conn)
            raise
        if not wait and acquired is not True:
            raise LockBusy(lock_id, label if label is not None else (key if isinstance(key, str) else None))
        body_failed = False
        try:
            yield
        except BaseException:
            body_failed = True
            raise
        finally:
            await _unlock(conn, lock_id, body_failed=body_failed)
