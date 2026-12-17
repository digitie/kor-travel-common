# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: pinvi@d64c3fe1 apps/api/app/middleware/rate_limit.py
# Modified: 2026-12-17 — 정책·식별·override는 앱에 남기고 창·해시·저장소·미들웨어만 옮겼다.
"""여러 worker·노드가 나누는 고정 창(fixed window) 요청 수 제한.

- 창: ``window_seconds``로 epoch를 자른 구간. bucket 행은 창 두 개 길이 뒤에 만료된다.
- bucket 키: ``HMAC-SHA256(secret, "<규칙>:<식별자>")``. 원래 식별자(IP·사용자 ID·e-mail)는
  저장소·로그·응답 어디에도 남지 않는다.
- 저장소: :class:`MemoryRateLimitBackend`(개발·시험, 프로세스 안)와
  :class:`PostgresRateLimitBackend`(운영, ``INSERT ... ON CONFLICT`` 한 문장).
  PostgreSQL 쪽은 이 transaction에만 ``synchronous_commit = off``를 건다 — 1분 창의 개수라 crash
  직전 몇백 ms의 증가를 잃어도 한도가 조금 느슨해질 뿐이고, 요청마다 WAL flush를 기다리지 않는다.
- 저장소 장애·상한(``store_timeout_seconds``) 초과: ``fail_open``(필수 인자, 기본값 없음 — 인증
  경로는 보통 False)이 True면 통과시키고, False면 503을 낸다. 저장소 I/O만 이 경계
  안에 두고 앱 handler 오류를 한도 오류로 바꾸지 않는다(이미 실행한 mutation을 다시 실행하지 않게).

어떤 요청이 어떤 규칙·식별자로 세어지는지(경로별 정책, 로그인 경로의 e-mail 식별, 운영자
차단·허용 override)는 앱이 ``resolve``로 정한다. 본문을 읽어야 하는 식별은 앱에 남긴다.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import inspect
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import ceil
from typing import Any, Protocol

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from .problems import problem_response

__all__ = [
    "FixedWindow",
    "MemoryRateLimitBackend",
    "PostgresRateLimitBackend",
    "RateLimitBackend",
    "RateLimitHit",
    "RateLimitMiddleware",
    "RateLimitRule",
    "bucket_hash",
    "fixed_window",
    "rate_limit_table_ddl",
]

logger = logging.getLogger(__name__)
_TABLE = re.compile(r"[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)?")


@dataclass(frozen=True, slots=True)
class RateLimitRule:
    name: str
    limit: int
    window_seconds: int = 60

    def __post_init__(self) -> None:
        if self.limit < 1 or self.window_seconds < 1:
            raise ValueError("limit와 window_seconds는 1 이상이어야 합니다.")


@dataclass(frozen=True, slots=True)
class FixedWindow:
    start: datetime
    reset_at: datetime
    expires_at: datetime

    def retry_after(self, now: datetime) -> int:
        """창이 끝날 때까지 남은 정수 초(1 이상)."""
        return max(1, ceil((self.reset_at - now).total_seconds()))


def fixed_window(now: datetime, window_seconds: int) -> FixedWindow:
    """``now``(aware)가 속한 창. 만료는 창 두 개 길이 뒤다(경계 직후 지각 증가를 받는다)."""
    if now.tzinfo is None:
        raise ValueError("now는 시간대가 있는 시각이어야 합니다.")
    epoch = int(now.timestamp())
    start = datetime.fromtimestamp(epoch - epoch % window_seconds, UTC)
    return FixedWindow(
        start=start,
        reset_at=start + timedelta(seconds=window_seconds),
        expires_at=start + timedelta(seconds=window_seconds * 2),
    )


def bucket_hash(secret: str | bytes, rule_name: str, identity: str) -> str:
    """원래 식별자를 남기지 않는 bucket 키."""
    key = secret.encode() if isinstance(secret, str) else secret
    if not key:
        raise ValueError("bucket 해시 비밀값이 비었습니다.")
    return hmac.new(key, f"{rule_name}:{identity}".encode(), hashlib.sha256).hexdigest()


class RateLimitBackend(Protocol):
    async def hit(
        self, *, bucket_hash: str, limit_name: str, window_start: datetime, expires_at: datetime,
    ) -> int:
        """bucket을 하나 올리고 새 개수를 돌려준다."""


class MemoryRateLimitBackend:
    """프로세스 안 저장소. 만료 bucket은 hit 때 지운다."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._counts: dict[tuple[str, datetime], tuple[int, datetime]] = {}

    def reset(self) -> None:
        self._counts.clear()

    async def hit(
        self, *, bucket_hash: str, limit_name: str, window_start: datetime, expires_at: datetime,
    ) -> int:
        del limit_name
        async with self._lock:
            # 만료는 요청 창 시각으로 판단한다(미들웨어 시계와 같은 기준, 별도 시계 없음).
            for key in [k for k, (_, exp) in self._counts.items() if exp <= window_start]:
                del self._counts[key]
            key = (bucket_hash, window_start)
            count = self._counts.get(key, (0, expires_at))[0] + 1
            self._counts[key] = (count, expires_at)
            return count


def _table(name: str) -> str:
    if not _TABLE.fullmatch(name):
        raise ValueError(f"표 이름 형식 오류: {name!r}")
    return name


def rate_limit_table_ddl(table: str = "rate_limit_buckets") -> str:
    """앱 migration이 실행할 bucket 표 DDL. 표 소유·권한은 앱이 정한다."""
    name = _table(table)
    index = name.replace(".", "_") + "_expires_at_idx"
    return (
        f"CREATE TABLE IF NOT EXISTS {name} (\n"
        "  bucket_hash text NOT NULL,\n"
        "  window_start timestamptz NOT NULL,\n"
        "  limit_name text NOT NULL,\n"
        "  count integer NOT NULL CHECK (count > 0),\n"
        "  expires_at timestamptz NOT NULL,\n"
        "  updated_at timestamptz NOT NULL DEFAULT now(),\n"
        "  PRIMARY KEY (bucket_hash, window_start)\n"
        ");\n"
        f"CREATE INDEX IF NOT EXISTS {index.rsplit('.', 1)[-1]} ON {name} (expires_at);"
    )


class PostgresRateLimitBackend:
    """``rate_limit_table_ddl`` 형식 표를 쓰는 공유 저장소. 요청마다 짧은 transaction 하나다."""

    def __init__(self, engine: AsyncEngine, *, table: str = "rate_limit_buckets") -> None:
        name = _table(table)
        self._engine = engine
        # FROM의 set_config는 같은 문장에서 평가된다(따로 SET LOCAL을 보내면 왕복이 하나 는다).
        self._hit_sql = text(
            f"INSERT INTO {name} AS b (bucket_hash, window_start, limit_name, count, expires_at)\n"
            "SELECT :bucket_hash, :window_start, :limit_name, 1, :expires_at\n"
            "FROM (SELECT set_config('synchronous_commit', 'off', true)) AS async_commit\n"
            "ON CONFLICT (bucket_hash, window_start) DO UPDATE SET\n"
            "  count = b.count + 1, limit_name = EXCLUDED.limit_name,\n"
            "  expires_at = GREATEST(b.expires_at, EXCLUDED.expires_at), updated_at = now()\n"
            "RETURNING count"
        )
        self._cleanup_sql = text(
            f"WITH expired AS (SELECT bucket_hash, window_start FROM {name}\n"
            "  WHERE expires_at < :cutoff ORDER BY expires_at LIMIT :batch_size\n"
            "  FOR UPDATE SKIP LOCKED)\n"
            f"DELETE FROM {name} AS b USING expired\n"
            "WHERE b.bucket_hash = expired.bucket_hash AND b.window_start = expired.window_start"
        )

    async def hit(
        self, *, bucket_hash: str, limit_name: str, window_start: datetime, expires_at: datetime,
    ) -> int:
        async with self._engine.begin() as connection:
            result = await connection.execute(self._hit_sql, {
                "bucket_hash": bucket_hash, "window_start": window_start,
                "limit_name": limit_name, "expires_at": expires_at,
            })
            return int(result.scalar_one())

    async def cleanup_expired(self, *, now: datetime | None = None, batch_size: int = 1000) -> int:
        """만료 bucket을 ``batch_size``개까지 지운다. lifespan 주기 task가 부른다."""
        if batch_size < 1:
            raise ValueError("batch_size는 1 이상이어야 합니다.")
        async with self._engine.begin() as connection:
            result = await connection.execute(
                self._cleanup_sql,
                {"cutoff": now or datetime.now(UTC), "batch_size": batch_size},
            )
            return int(result.rowcount or 0)


@dataclass(frozen=True, slots=True)
class RateLimitHit:
    """``resolve``가 돌려주는 한 요청의 셈 단위. ``limit``은 규칙 상한을 덮는 개별 상한이다."""

    rule: RateLimitRule
    identity: str
    limit: int | None = None


Resolve = Callable[[Request], "RateLimitHit | None | Awaitable[RateLimitHit | None]"]
RenderLimited = Callable[[Request, RateLimitHit, int, int], Response]


class RateLimitMiddleware:
    """``resolve(request)``가 정한 규칙·식별자로 세고, 넘으면 429를 낸다.

    ``resolve``는 동기·비동기 둘 다 된다. ``None``이면 세지 않는다(OPTIONS·health 등).
    ``Request``는 본문 없이 만든다 — 헤더·경로·client만 읽는다.
    기본 429 본문은 problem ``RATE_LIMITED``와 확장 멤버 ``limit``·``window_seconds``다.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        resolve: Resolve,
        backend: RateLimitBackend,
        secret: str | bytes,
        fail_open: bool,
        store_timeout_seconds: float = 1.0,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        render_limited: RenderLimited | None = None,
        render_unavailable: Callable[[Request], Response] | None = None,
    ) -> None:
        if not secret:
            raise ValueError("bucket 해시 비밀값이 비었습니다.")
        self.app = app
        self.resolve = resolve
        self.backend = backend
        self.secret = secret
        self.fail_open = fail_open
        if not store_timeout_seconds > 0:
            raise ValueError("store_timeout_seconds는 양수여야 합니다.")
        self.store_timeout_seconds = store_timeout_seconds
        self.clock = clock
        self.render_limited = render_limited
        self.render_unavailable = render_unavailable

    async def _resolve(self, request: Request) -> RateLimitHit | None:
        value: Any = self.resolve(request)
        if inspect.isawaitable(value):
            value = await value
        return value

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        hit = await self._resolve(request)
        if hit is None:
            await self.app(scope, receive, send)
            return
        now = self.clock()
        window = fixed_window(now, hit.rule.window_seconds)
        limit = hit.rule.limit if hit.limit is None else hit.limit
        try:
            async with asyncio.timeout(self.store_timeout_seconds):
                count = await self.backend.hit(
                    bucket_hash=bucket_hash(self.secret, hit.rule.name, hit.identity),
                    limit_name=hit.rule.name, window_start=window.start,
                    expires_at=window.expires_at,
                )
        except (SQLAlchemyError, OSError) as exc:  # TimeoutError(저장소 상한 초과)도 OSError다
            logger.warning(
                "rate_limit.store_unavailable error_type=%s limit_name=%s",
                type(exc).__name__, hit.rule.name,
            )
            if self.fail_open:
                await self.app(scope, receive, send)
                return
            response = (
                self.render_unavailable(request) if self.render_unavailable is not None
                else problem_response(
                    status=503, detail="요청 한도 확인 저장소를 사용할 수 없습니다.",
                    instance=request.url.path, code="RATE_LIMIT_UNAVAILABLE", retry_after=5,
                )
            )
            await response(scope, receive, send)
            return
        if count <= limit:
            await self.app(scope, receive, send)
            return
        retry_after = window.retry_after(now)
        response = (
            self.render_limited(request, hit, limit, retry_after)
            if self.render_limited is not None
            else problem_response(
                status=429, detail="요청 한도를 초과했습니다. 잠시 후 다시 시도해 주세요.",
                instance=request.url.path, code="RATE_LIMITED", retry_after=retry_after,
                extra={"limit": limit, "window_seconds": hit.rule.window_seconds},
            )
        )
        await response(scope, receive, send)
