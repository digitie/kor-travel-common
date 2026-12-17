# SPDX-License-Identifier: GPL-3.0-or-later AND GPL-3.0-only
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-map@b4489a1d7 src/kortravelmap/infra/advisory_lock.py
# 함께 합친 원천(PROVENANCE PV-233 수정 열): kor-travel-map@b4489a1d7 src/kortravelmap/cli/mutex.py,
#   kor-travel-geo@fa8f1e7b src/kortravelgeo/infra/concurrency.py(GPL-3.0-only),
#   kor-travel-concierge@6944497 backend/ktc/core/database.py(bootstrap xact lock)
# Derived-From: advisory_lock_key, advisory_lock, try_advisory_lock, connection_advisory_lock,
#   discard_connection, discard_connection_on_failure, acquire/release_session_advisory_lock, mutex 키 규약,
#   AdvisoryLockKey.as_int, cross_process_lock
# Modified: 2026-12-17 — 세 앱의 helper를 합쳤다. 실패·취소·해제 실패 시 연결을 폐기하는 Map
#   connection_advisory_lock 규칙을 모든 session lock에 적용했다.
#   2026-12-18 — 공유 잠금(`shared=True`, Geo cross_process_lock 공유 모드)을 모든 잠금에 더했다.
"""PostgreSQL advisory lock과 CLI mutex(SQLAlchemy asyncio 필요 — 예: extra `ops`).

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
  획득·본문이 실패·취소되거나 해제가 실패하면 연결을 폐기(invalidate)한다 — 그대로 pool에
  돌아가면 lock을 쥔 연결이 남아 다음 실행이 영원히 기다린다(Map `connection_advisory_lock` 규칙).
- transaction-level(`xact_advisory_lock`·`try_xact_advisory_lock`): commit/rollback에 풀린다.
  bootstrap·migration처럼 transaction 하나로 끝나는 작업에 쓴다.
- `exclusive(engine, key)`: 전용 AUTOCOMMIT 연결로 잡고 본문 동안 쥔다. 본문은 다른 연결을 쓴다.
  `wait=False`(기본)면 이미 누가 잡고 있을 때 `LockBusy`를 올린다(Geo `cross_process_lock`).

공유 잠금: 모든 잠금 함수는 `shared=True`를 받는다(`pg_advisory_lock_shared` 계열). 공유 잠금끼리는
함께 쥘 수 있고 같은 키의 배타 잠금과는 서로 막는다 — 읽기 여러 개는 함께 돌고 쓰기 하나는 홀로
돌게 할 때 쓴다(Geo 원본 공유 모드). 해제도 같은 모드로 해야 하므로(`pg_advisory_unlock_shared`)
`release_session_advisory_lock`에는 잡을 때와 같은 `shared`를 준다. 함수 이름의 `exclusive`는 "전용
연결"이라는 뜻으로 남긴다(`exclusive(engine, key, shared=True)`가 Geo `cross_process_lock(shared=True)`).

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
    "acquire_session_advisory_lock",
    "advisory_lock",
    "advisory_lock_key",
    "discard_connection",
    "discard_connection_on_failure",
    "exclusive",
    "mutex_key",
    "namespaced_lock_key",
    "release_session_advisory_lock",
    "try_advisory_lock",
    "try_xact_advisory_lock",
    "xact_advisory_lock",
]

logger = logging.getLogger("kortravelcommon.pg_advisory")

_INT64_MIN = -(2**63)
_INT64_MAX = 2**63 - 1

LockKey = str | int
_PENDING_DISCARDS: set[asyncio.Future[Any]] = set()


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
    if isinstance(namespace, bool) or not isinstance(namespace, int) or not 0 <= namespace < 2**31:
        raise ValueError("namespace는 0 이상 2^31 미만의 정수여야 합니다(IntEnum 허용).")
    namespace = int(namespace)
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
        return int(key)
    if isinstance(key, str):
        return advisory_lock_key(key)
    raise TypeError("lock 키는 문자열이나 정수여야 합니다.")


async def _scalar(conn: Any, sql: str, lock_id: int) -> Any:
    result = await conn.execute(text(sql), {"lock_id": lock_id})
    return result.scalar()


async def discard_connection(connection: Any) -> None:
    """상태를 믿을 수 없는 연결을 pool에 돌려보내지 않고 버린다(invalidate).

    session-level advisory lock은 rollback으로 풀리지 않고 pool의 reset-on-return도 ROLLBACK만
    한다. lock을 쥐었을지 모르는 연결을 그대로 돌려보내면 lock을 쥔 채 재사용된다. invalidate는
    물리 연결을 닫으므로 서버가 그 backend의 lock을 모두 푼다. 실패는 경고로만 남긴다.
    """
    # 두 번째 취소가 와도 폐기는 끝까지 가게 shield한다(취소는 그대로 올린다).
    task = asyncio.ensure_future(connection.invalidate())
    _PENDING_DISCARDS.add(task)  # 바깥이 취소돼도 GC되지 않게 끝날 때까지 강한 참조
    task.add_done_callback(_PENDING_DISCARDS.discard)
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError:
        raise
    except Exception:  # noqa: BLE001 - 이미 다른 예외가 전파되는 중이다
        logger.warning("advisory lock 연결 폐기 실패", exc_info=True)


@asynccontextmanager
async def discard_connection_on_failure(connection: Any) -> AsyncIterator[None]:
    """감싼 구간이 실패·취소되면 연결을 버린다. lock helper **바깥**에 두면 해제 실패까지 덮는다."""
    try:
        yield
    except BaseException:
        await discard_connection(connection)
        raise


async def _pinned(conn: Any) -> Any:
    """lock을 걸고 풀 연결. `AsyncSession`은 `AsyncConnection`에 묶인(bind) 것만 받는다.

    engine에 묶인 session은 commit·rollback 때 연결을 pool로 돌려보내므로, lock을 쥔 연결이 새고
    해제는 닫힌 연결에서 실패한다.
    """
    if hasattr(conn, "get_bind"):
        from sqlalchemy.ext.asyncio import AsyncConnection

        if not isinstance(getattr(conn, "bind", None), AsyncConnection):
            raise TypeError(
                "session lock에는 AsyncConnection이나 AsyncSession(bind=AsyncConnection)을 준다."
            )
        return await conn.connection()
    return conn


def _fn(name: str, shared: bool) -> str:
    """잠금 함수 SQL. `shared`면 `_shared` 계열(같은 키의 배타 잠금과 서로 막는다)."""
    if type(shared) is not bool:
        raise TypeError("shared는 bool이어야 합니다.")
    return f"SELECT {name}{'_shared' if shared else ''}(:lock_id)"


async def acquire_session_advisory_lock(conn: Any, key: LockKey, *, shared: bool = False) -> None:
    """`pg_advisory_lock`(`shared`면 `_shared`) 한 문장(기다린다). 해제·폐기 규칙은 호출자가 맡는다."""
    await _scalar(conn, _fn("pg_advisory_lock", shared), _lock_id(key))


async def release_session_advisory_lock(conn: Any, key: LockKey, *, shared: bool = False) -> bool:
    """`pg_advisory_unlock`(`shared`면 `_shared`) 한 문장. 그 모드로 쥐고 있지 않았으면 False."""
    return await _scalar(conn, _fn("pg_advisory_unlock", shared), _lock_id(key)) is True


async def _release_or_discard(connection: Any, lock_id: int, *, shared: bool = False) -> None:
    """본문 성공 뒤 해제. 실패·취소되면 연결을 버리고 그 예외를 올린다."""
    try:
        released = await _scalar(connection, _fn("pg_advisory_unlock", shared), lock_id)
    except BaseException:
        await discard_connection(connection)
        raise
    if released is not True:
        logger.warning("advisory lock %s 해제 시 잡혀 있지 않았다", lock_id)


@asynccontextmanager
async def _session_lock(
    conn: Any, lock_id: int, sql: str, *, commit_after_acquire: bool, shared: bool = False
) -> AsyncIterator[bool]:
    if commit_after_acquire and hasattr(conn, "get_bind"):
        raise TypeError("commit_after_acquire는 AsyncConnection에만 쓴다(session의 transaction 밑에서 commit하지 않게).")
    connection = await _pinned(conn)
    try:
        acquired = await _scalar(connection, sql, lock_id)
        if commit_after_acquire:
            await connection.commit()
    except BaseException:
        # 획득 여부를 알 수 없다(기다리는 중 취소되면 서버가 나중에 줄 수도 있다).
        await discard_connection(connection)
        raise
    held = acquired is not False  # pg_advisory_lock은 void(None), try는 bool
    try:
        yield held
    except BaseException:
        if held:
            # 본문이 실패·취소되면 해제를 시도하지 않고 버린다 — 중단된 transaction의 unlock 실패가
            # 원래 예외를 가리지 않고, 서버가 lock을 푼다(Map connection_advisory_lock 규칙).
            await discard_connection(connection)
        raise
    if held:
        if commit_after_acquire and connection.in_transaction():
            # 본문이 열어 둔 transaction은 commit하지 않고 되감는다(Map 원식).
            try:
                await connection.rollback()
            except BaseException:
                await discard_connection(connection)
                raise
        await _release_or_discard(connection, lock_id, shared=shared)
        if commit_after_acquire:
            try:
                await connection.commit()
            except BaseException:
                await discard_connection(connection)
                raise


@asynccontextmanager
async def advisory_lock(
    conn: Any, key: LockKey, *, commit_after_acquire: bool = False, shared: bool = False
) -> AsyncIterator[None]:
    """**기다리는** session-level lock(`pg_advisory_lock`).

    `conn`은 `AsyncConnection`이거나 **연결 하나에 고정된** `AsyncSession`이다(본문이 commit해
    session이 다른 연결로 옮겨 가면 풀 수 없다). 획득·본문이 실패·취소되면 연결을 버리고, 본문이
    성공하면 같은 연결에서 푼다(실패하면 버리고 올린다).

    `commit_after_acquire=True`(AsyncConnection 전용)면 획득 SELECT의 autobegin을 곧바로 commit하고,
    본문이 열어 둔 transaction은 해제 전에 되감고, 해제 뒤 commit한다 — 본문이 같은 연결을 단계별
    transaction으로 쓰는 경우(Map `connection_advisory_lock`).

    `shared=True`면 공유 잠금(`pg_advisory_lock_shared`)이고 같은 모드로 푼다.
    """
    async with _session_lock(
        conn, _lock_id(key), _fn("pg_advisory_lock", shared),
        commit_after_acquire=commit_after_acquire, shared=shared,
    ):
        yield


@asynccontextmanager
async def try_advisory_lock(
    conn: Any, key: LockKey, *, commit_after_acquire: bool = False, shared: bool = False
) -> AsyncIterator[bool]:
    """**기다리지 않는** session-level lock. 잡았으면 True로 들어간다. 규칙은 `advisory_lock`과 같다."""
    async with _session_lock(
        conn, _lock_id(key), _fn("pg_try_advisory_lock", shared),
        commit_after_acquire=commit_after_acquire, shared=shared,
    ) as held:
        yield held


async def xact_advisory_lock(conn: Any, key: LockKey, *, shared: bool = False) -> None:
    """현재 transaction이 끝날 때까지 쥐는 lock(`pg_advisory_xact_lock`, `shared`면 `_shared`). 기다린다."""
    await _scalar(conn, _fn("pg_advisory_xact_lock", shared), _lock_id(key))


async def try_xact_advisory_lock(conn: Any, key: LockKey, *, shared: bool = False) -> bool:
    """현재 transaction 동안의 lock을 기다리지 않고 시도한다(`shared`면 공유 잠금)."""
    return await _scalar(conn, _fn("pg_try_advisory_xact_lock", shared), _lock_id(key)) is True


@asynccontextmanager
async def exclusive(
    engine: Any,
    key: LockKey,
    *,
    wait: bool = False,
    label: str | None = None,
    shared: bool = False,
) -> AsyncIterator[None]:
    """전용 AUTOCOMMIT 연결로 lock을 쥐고 본문을 실행한다.

    `wait=False`면 이미 잡혀 있을 때 `LockBusy`. 본문 DB 작업은 다른 연결·session으로 한다
    (이 연결은 lock만 쥔다 — transaction이 중단돼 unlock이 거부되는 일이 없다). `shared=True`면
    공유 잠금이다 — 다른 공유 잠금과는 함께 잡히고, 같은 키의 배타 잠금이 있으면 `LockBusy`
    (`wait=True`면 기다린다).
    """
    lock_id = _lock_id(key)
    sql = _fn("pg_advisory_lock" if wait else "pg_try_advisory_lock", shared)
    async with engine.connect() as raw:
        conn = await raw.execution_options(isolation_level="AUTOCOMMIT")
        try:
            acquired = await _scalar(conn, sql, lock_id)
        except BaseException:
            # 기다리는 중 취소되면 서버가 나중에 lock을 줄 수도 있다 — 연결을 버린다.
            await discard_connection(conn)
            raise
        if not wait and acquired is not True:
            raise LockBusy(lock_id, label if label is not None else (key if isinstance(key, str) else None))
        try:
            yield
        finally:
            # 이 연결은 lock만 쥔다(AUTOCOMMIT) — 본문이 실패해도 해제 문은 거부되지 않는다.
            await _release_or_discard(conn, lock_id, shared=shared)
