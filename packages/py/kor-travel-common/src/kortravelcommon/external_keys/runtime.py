# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""공개 API 키로 들어온 요청을 확인하는 프로세스 안의 저장소.

요청은 DB를 기다리지 않는다. 뒤에서 도는 작업 하나가 ``INTERVAL_SECONDS``마다 쌓인 호출 수를 쓰고 키
목록을 다시 읽는다. 확인과 한도 계산은 메모리에 있는 것으로 한다.

- **폐기:** 폐기한 프로세스는 ``refresh()``로 바로, 나머지는 다음 읽기에서 막는다. 정상 DB에서 5초 안에 반영하는 것이 목표다.
- **DB를 읽지 못할 때:** 마지막 목록을 ``MAX_STALE_SECONDS``까지 쓴다. 그 뒤에는 폐기를 모르므로
  모두 503이다. 처음부터 읽지 못했어도 앱은 뜨고 외부 키만 503이다.
- **한도:** 시각 1분과 KST 하루의 고정 창이다. 프로세스마다 세고 목록을 갱신할 때 DB에서 합친다. 서버 보호용이며
  정확한 계산에 쓰지 않는다. 다시 떠도 그날과 그 1분의 수를 이어서 센다.
- **사용량:** 키, 날짜, 경로 틀마다 호출 수와 한도로 막은 수만 남긴다. 주소와 값은 남기지 않는다.
"""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import logging
import math
import re
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, Literal

from sqlalchemy import case, func, select, text
from sqlalchemy.dialects.postgresql import insert

from ..callers import EXTERNAL, EXTERNAL_SCOPE_PREFIX, PUBLIC_READ, Caller
from ..public_api_keys import hash_public_api_key
from ..service_tokens import ServiceKey
from .store import KST, PublicApiKeyTables, normalize_site

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

__all__ = [
    "INTERVAL_SECONDS",
    "MAX_STALE_SECONDS",
    "ApiKeyRejected",
    "ApiKeyRejectReason",
    "PublicApiKeys",
    "Via",
]

_LOG = logging.getLogger("kortravelcommon.external_keys")

#: 동기화 시작 간격(초). 전파 목표 5초의 나머지 절반은 DB 처리와 실행 지연에 둔다.
INTERVAL_SECONDS: Final = 2.5
#: DB 장애 응답의 재시도 안내는 내부 동기화 주기와 무관하다.
_UNAVAILABLE_RETRY_SECONDS: Final = 5
#: 마지막으로 읽은 목록을 쓰는 상한(초).
MAX_STALE_SECONDS: Final = 60.0
#: 읽기나 쓰기 한 번의 상한(초).
IO_TIMEOUT_SECONDS: Final = 4.0
#: 쓰는 중인 행을 포함한 경로별 사용량의 상한. 넘으면 키·날짜별로 합산한다.
#: 합산 행은 활성 목록의 키당 이틀분까지 둔다. 목록 축소 전 미저장 행은 저장할 때까지 보존한다.
MAX_PENDING_USAGE: Final = 5_000
_OTHER: Final = "(기타)"
_BATCH: Final = 500

Via = Literal["header", "query"]
ApiKeyRejectReason = Literal[
    "unavailable", "missing", "duplicate", "invalid", "expired", "query", "site", "scope", "limit"
]
REASONS: Final[tuple[ApiKeyRejectReason, ...]] = (
    "unavailable", "missing", "duplicate", "invalid", "expired", "query", "site", "scope", "limit",
)
_PREFIX = re.compile(r"[a-z][a-z0-9_]*")


class ApiKeyRejected(Exception):
    """통과하지 못한 사유. 키의 값은 없다.

    ``unavailable``은 키 목록을 읽지 못함, ``missing``은 키 없음, ``duplicate``는 같은 자리에 둘 이상,
    ``invalid``는 모르는 키나 폐기한 키, ``expired``는 만료, ``query``는 주소로 받지 않는 키,
    ``site``는 허용하지 않은 사이트, ``scope``는 권한 없음, ``limit``은 호출 한도 초과다.
    ``unavailable``과 ``limit``에는 다시 부를 때까지의 초(``retry_after``)가 있다.
    """

    def __init__(self, reason: ApiKeyRejectReason, *, retry_after: int | None = None) -> None:
        super().__init__(reason)
        self.reason: ApiKeyRejectReason = reason
        self.retry_after = retry_after


@dataclass(frozen=True, slots=True)
class _Key:
    id: Any
    digest: str = field(repr=False)
    caller: Caller | None
    expires_at: float
    per_minute: int | None
    per_day: int | None
    sites: frozenset[str] | None


@dataclass(slots=True)
class _Meter:
    """키 하나의 두 창. ``seen``은 DB의 합계, ``sent``는 쓰는 중, ``new``는 아직 쓰지 않은 수다."""

    day: date
    minute: datetime
    day_seen: int = 0
    day_sent: int = 0
    day_new: int = 0
    minute_seen: int = 0
    minute_sent: int = 0
    minute_new: int = 0
    used_at: float = 0.0

    def roll(self, day: date, minute: datetime) -> None:
        if day != self.day:
            self.day, self.day_seen, self.day_sent, self.day_new = day, 0, 0, 0
        if minute != self.minute:
            self.minute, self.minute_seen, self.minute_sent, self.minute_new = minute, 0, 0, 0


@dataclass(frozen=True, slots=True)
class _Snapshot:
    by_digest: Mapping[str, _Key] = field(repr=False)
    empty: bool
    read_at: float


class PublicApiKeys:
    """프로세스마다 하나 둔다. 앱의 lifespan에서 ``start()``와 ``stop()``을 부른다.

    ``server_keys``에는 앱이 받는 서버 키를 모두 준다. 그 값과 같은 외부 키는 쓰지 않는다. 같은 값이
    두 역할을 하면 외부 키로 내부 기능에 들어갈 수 있기 때문이다.

    ``fallback_sha256``은 DB에 살아 있는 키가 **하나도 없을 때만** 받는 키의 SHA-256이다. 이 방식을
    이미 쓰는 앱만 준다.
    """

    def __init__(
        self, engine: AsyncEngine, tables: PublicApiKeyTables, *,
        server_keys: Iterable[ServiceKey] = (), fallback_sha256: Iterable[str] = (),
        clock: Callable[[], float] = time.time, monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._engine = engine
        self._tables = tables
        self._reserved = frozenset(d for key in server_keys for d in key.sha256)
        self._fallback = frozenset(fallback_sha256) - self._reserved
        self._clock = clock
        self._monotonic = monotonic
        self._now: _Snapshot | None = None
        self._meters: dict[Any, _Meter] = {}
        self._usage: dict[tuple[Any, date, str], list[int]] = {}
        self._overflow: dict[tuple[Any, date, str], list[int]] = {}
        self._results: dict[str, int] = dict.fromkeys(("accepted", *REASONS), 0)
        self._reading = asyncio.Lock()
        self._writing = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None
        self._failed: dict[str, bool] = {}
        self._writes = 0

    def __repr__(self) -> str:
        return f"PublicApiKeys(loaded={self._now is not None})"

    # ── 요청 ──────────────────────────────────────────────────────────────

    def authenticate(
        self, value: str | None, *, via: Via = "header", site: str | None = None,
        scope: str = PUBLIC_READ, operation: str | None = None, require_query_sites: bool = False,
    ) -> Caller:
        """키를 확인하고 호출 하나를 센다. DB를 읽지 않는다. 통과하지 못하면 :class:`ApiKeyRejected`.

        ``site``는 브라우저가 보낸 ``Origin``이나 ``Referer``다. 브라우저 밖에서 꾸밀 수 있으므로 키를
        훔친 사람을 막지 못한다. ``operation``은 경로 틀이며 사용량에 남는다.
        """
        try:
            caller = self._check(value, via, site, scope, operation or _OTHER, require_query_sites)
        except ApiKeyRejected as rejected:
            self._results[rejected.reason] += 1
            raise
        self._results["accepted"] += 1
        return caller

    def recognizes(self, value: str | None) -> bool:
        """지금 받는 키인지만 본다. 호출을 세지 않는다. **통과시키는 데 쓰지 않는다.**

        외부 키를 받지 않는 경로가 "아는 키지만 권한이 없음"(403)과 "모르는 키"(401)를 나눌 때 쓴다.
        키 목록을 읽지 못한 동안은 거짓이다.
        """
        now = self._now
        if not value or now is None or self._monotonic() - now.read_at > MAX_STALE_SECONDS:
            return False
        digest = hash_public_api_key(value)
        key = now.by_digest.get(digest)
        if key is None:
            return now.empty and digest in self._fallback
        return key.caller is not None and key.expires_at > self._clock()

    def reject(self, reason: ApiKeyRejectReason) -> ApiKeyRejected:
        """헤더를 읽다가 막은 것도 함께 센다."""
        self._results[reason] += 1
        return ApiKeyRejected(reason)

    def _check(
        self, value: str | None, via: Via, site: str | None, scope: str, operation: str,
        require_query_sites: bool,
    ) -> Caller:
        if not scope.startswith(EXTERNAL_SCOPE_PREFIX):
            raise ValueError("외부 키로 내부 권한을 확인할 수 없습니다")
        now = self._now
        if now is None or self._monotonic() - now.read_at > MAX_STALE_SECONDS:
            raise ApiKeyRejected("unavailable", retry_after=_UNAVAILABLE_RETRY_SECONDS)
        if value is None or not value.strip():
            raise ApiKeyRejected("missing")
        digest = hash_public_api_key(value)
        key = now.by_digest.get(digest)
        if key is None and now.empty and digest in self._fallback:
            if require_query_sites and via == "query":
                raise ApiKeyRejected("query")
            return self._fallback_caller(scope)
        if key is None or key.caller is None or not hmac.compare_digest(digest, key.digest):
            raise ApiKeyRejected("invalid")
        moment = self._clock()
        if key.expires_at <= moment:
            raise ApiKeyRejected("expired")
        if require_query_sites and via == "query" and not key.sites:
            raise ApiKeyRejected("query")
        if key.sites is not None:
            if via == "query" and not key.sites:
                raise ApiKeyRejected("query")
            if key.sites and _site_of(site) not in key.sites:
                raise ApiKeyRejected("site")
        if scope not in key.caller.scopes:
            raise ApiKeyRejected("scope")
        self._count(key, moment, operation)
        return key.caller

    @staticmethod
    def _fallback_caller(scope: str) -> Caller:
        if scope != PUBLIC_READ:
            raise ApiKeyRejected("scope")
        return Caller(EXTERNAL, "fallback", frozenset({PUBLIC_READ}), "external:fallback")

    def _count(self, key: _Key, moment: float, operation: str) -> None:
        day, minute = _windows(moment)
        row = self._usage_row(key.id, day, operation)
        meter = self._meters.get(key.id)
        if meter is None:
            meter = self._meters[key.id] = _Meter(day, minute)
        meter.roll(day, minute)
        wait: float | None = None
        if key.per_day is not None and meter.day_seen + meter.day_sent + meter.day_new >= key.per_day:
            wait = _next_day(day) - moment
        elif key.per_minute is not None and (
            meter.minute_seen + meter.minute_sent + meter.minute_new >= key.per_minute
        ):
            wait = minute.timestamp() + 60 - moment
        if wait is not None:
            row[1] += 1
            raise ApiKeyRejected("limit", retry_after=max(1, math.ceil(wait)))
        row[0] += 1
        meter.day_new += 1
        meter.minute_new += 1
        meter.used_at = moment

    def _usage_row(self, key_id: Any, day: date, operation: str) -> list[int]:
        """경로별 행과 (기타) 행은 같은 키·날짜·경로를 중복 소유하지 않는다."""
        spot = (key_id, day, operation)
        if spot in self._usage:
            return self._usage[spot]
        if len(self._usage) < MAX_PENDING_USAGE and spot not in self._overflow:
            self._usage[spot] = [0, 0]
            return self._usage[spot]
        other = (key_id, day, _OTHER)
        if other in self._usage:
            return self._usage[other]
        if other not in self._overflow:
            # 자정을 넘긴 쓰기도 보존한다. 장기 쓰기 장애나 키 교체로 자리까지 소진되면
            # 새 행이 필요한 호출만 계량 전에 막는다. 기존 호출을 지우거나 다른 키에 더하지 않는다.
            if self._now is None or len(self._overflow) >= 2 * len(self._now.by_digest):
                raise ApiKeyRejected("unavailable", retry_after=_UNAVAILABLE_RETRY_SECONDS)
            self._overflow[other] = [0, 0]
        return self._overflow[other]

    # ── 뒤에서 도는 작업 ───────────────────────────────────────────────────

    async def start(self) -> None:
        """한 번 읽어 보고 뒤에서 도는 작업을 띄운다. DB가 안 돼도 실패하지 않는다."""
        if self._task is None or self._task.done():
            started = self._monotonic()
            await self.refresh()
            self._task = asyncio.create_task(self._run(started), name="kt-public-api-keys")

    async def stop(self) -> None:
        """작업을 끝내고 남은 사용량을 쓴다. 상한은 ``IO_TIMEOUT_SECONDS``다."""
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await self.flush()

    async def _run(self, started: float) -> None:
        while True:
            # 첫 조회부터 처리 시간을 뺀다. 늦으면 한 번 양보하고 밀린 주기를 반복하지 않는다.
            await asyncio.sleep(max(0.0, started + INTERVAL_SECONDS - self._monotonic()))
            started = self._monotonic()
            await self.flush()
            await self.refresh()

    async def refresh(self) -> bool:
        """키 목록과 호출 수를 다시 읽는다. 발급이나 폐기를 commit한 뒤 부른다. 실패하면 거짓이다."""
        async with self._reading:
            started, writes = self._monotonic(), self._writes
            try:
                async with asyncio.timeout(IO_TIMEOUT_SECONDS), self._engine.begin() as conn:
                    await _bound(conn)
                    keys, counters = await self._read(conn)
            except Exception as exc:  # 드라이버마다 오류가 달라 모두 "읽지 못함"으로 본다
                self._note("read", exc)
                return False
            self._note("read", None)
            self._now = _Snapshot(keys, not keys, started)
            # 읽는 동안 우리가 쓴 것이 있으면 이 합계에 들어갔는지 알 수 없다. 다음 읽기를 쓴다.
            self._merge(counters if writes == self._writes and not self._writing.locked() else ())
            return True

    async def _read(self, conn: AsyncConnection) -> tuple[dict[str, _Key], list[Any]]:
        table, counters = self._tables.keys.c, self._tables.counters.c
        rows = await conn.execute(select(
            self._tables.id.label("key_id"), table.key_hash, table.scopes, table.expires_at,
            table.per_minute, table.per_day, table.sites,
        ).where(table.state == "active"))
        found: dict[str, _Key] = {}
        reserved = False
        broken: Exception | None = None
        for row in rows:
            if row.key_hash in self._reserved:
                reserved = True
            else:
                try:
                    found[row.key_hash] = _key(row)
                    continue
                except Exception as exc:  # 한 행 때문에 목록 전체를 잃지 않는다
                    broken = exc
            # 쓸 수 없는 행도 "살아 있는 키가 있다"에는 들어간다. 그래야 대체 키가 열리지 않는다.
            found[row.key_hash] = _Key(row.key_id, row.key_hash, None, math.inf, None, None, None)
        self._note("reserved", ValueError() if reserved else None)
        self._note("row", broken)
        today, _ = _windows(self._clock())
        used = await conn.execute(select(
            counters.key_id, counters.day, counters.day_count, counters.minute, counters.minute_count
        ).where(counters.day >= today))
        return found, list(used)

    def _merge(self, counters: Iterable[Any]) -> None:
        moment = self._clock()
        day, minute = _windows(moment)
        active = {key.id for key in self._now.by_digest.values()
                  if key.caller is not None and key.expires_at > moment} if self._now else set()
        for row in counters:
            if row.key_id not in active or (row.day != day and row.minute != minute):
                continue
            meter = self._meters.get(row.key_id)
            if meter is None:
                meter = self._meters[row.key_id] = _Meter(day, minute)
            meter.roll(day, minute)
            meter.day_seen = int(row.day_count) if row.day == day else 0
            meter.minute_seen = int(row.minute_count) if row.minute == minute else 0
        # 사용량이 남은 키는 폐기·만료 뒤에도 쓰기가 끝날 때까지 계량을 유지한다.
        pending = {key_id for bucket in (self._usage, self._overflow) for key_id, _, _ in bucket}
        for key_id, meter in list(self._meters.items()):
            if key_id in pending:
                continue
            if key_id not in active or (meter.day != day and meter.minute != minute):
                del self._meters[key_id]

    async def flush(self) -> bool:
        """쌓인 호출 수를 쓴다. 실패하면 다음에 다시 쓴다."""
        async with self._writing:
            # 여기부터 await까지는 다른 요청이 끼어들지 않는다. 쓰는 동안 창이 바뀔 수 있어 값을 떠 둔다.
            # 기록 중에도 행을 예약한다. 실패·취소 때 합치면서 상한을 넘지 않도록 성공한 수만 뺀다.
            usage = {spot: counts.copy() for bucket in (self._usage, self._overflow)
                     for spot, counts in bucket.items()}
            sent: list[tuple[_Meter, dict[str, Any]]] = []
            for key_id, meter in self._meters.items():
                if meter.day_new or meter.minute_new:
                    meter.day_sent, meter.day_new = meter.day_new, 0
                    meter.minute_sent, meter.minute_new = meter.minute_new, 0
                    sent.append((meter, {
                        "key_id": key_id, "last_used_at": datetime.fromtimestamp(meter.used_at, UTC),
                        "day": meter.day, "day_count": meter.day_sent,
                        "minute": meter.minute, "minute_count": meter.minute_sent,
                    }))
            if not usage and not sent:
                return True
            done = False
            try:
                async with asyncio.timeout(IO_TIMEOUT_SECONDS), self._engine.begin() as conn:
                    await _bound(conn)
                    await self._write(conn, usage, [row for _, row in sent])
                done = True
                self._note("write", None)
            except Exception as exc:
                self._note("write", exc)
            finally:  # 취소돼도 센 것을 잃지 않는다
                self._writes += 1
                self._settle(sent, done=done)
                if done:
                    for spot, (requests, limited) in usage.items():
                        bucket = self._usage if spot in self._usage else self._overflow
                        row = bucket[spot]
                        row[0] -= requests
                        row[1] -= limited
                        if not any(row):
                            del bucket[spot]
                    self._merge(())
            return done

    @staticmethod
    def _settle(sent: list[tuple[_Meter, dict[str, Any]]], *, done: bool) -> None:
        """쓰는 중이던 수를 DB의 합계나 아직 쓰지 않은 수로 옮긴다. 지난 창의 것은 버린다."""
        for meter, row in sent:
            if meter.day == row["day"]:
                if done:
                    meter.day_seen += meter.day_sent
                else:
                    meter.day_new += meter.day_sent
                meter.day_sent = 0
            if meter.minute == row["minute"]:
                if done:
                    meter.minute_seen += meter.minute_sent
                else:
                    meter.minute_new += meter.minute_sent
                meter.minute_sent = 0

    async def _write(
        self, conn: AsyncConnection, usage: Mapping[tuple[Any, date, str], list[int]],
        rows: list[dict[str, Any]],
    ) -> None:
        # 여러 worker가 같은 순서로 잠그게 번호 순으로 쓴다.
        counters = self._tables.counters
        rows.sort(key=lambda row: str(row["key_id"]))
        for start in range(0, len(rows), _BATCH):
            stmt = insert(counters).values(rows[start:start + _BATCH])
            new, old = stmt.excluded, counters.c
            await conn.execute(stmt.on_conflict_do_update(index_elements=[old.key_id], set_={
                "last_used_at": func.greatest(old.last_used_at, new.last_used_at),
                "day": func.greatest(old.day, new.day),
                "day_count": _window_sum(old.day, new.day, old.day_count, new.day_count),
                "minute": func.greatest(old.minute, new.minute),
                "minute_count": _window_sum(old.minute, new.minute, old.minute_count, new.minute_count),
            }))
        table = self._tables.usage
        lines = sorted(
            ({"key_id": key_id, "day": day, "operation": operation, "requests": row[0], "limited": row[1]}
             for (key_id, day, operation), row in usage.items()),
            key=lambda line: (str(line["key_id"]), line["day"], line["operation"]),
        )
        for start in range(0, len(lines), _BATCH):
            stmt = insert(table).values(lines[start:start + _BATCH])
            await conn.execute(stmt.on_conflict_do_update(
                index_elements=[table.c.key_id, table.c.day, table.c.operation], set_={
                    "requests": table.c.requests + stmt.excluded.requests,
                    "limited": table.c.limited + stmt.excluded.limited,
                }))

    def _note(self, what: str, exc: Exception | None) -> None:
        """상태가 바뀔 때만 한 줄 남긴다. 오류 문구에는 접속 정보가 있을 수 있어 종류만 적는다."""
        failed = exc is not None
        if failed != self._failed.get(what, False):
            self._failed[what] = failed
            if failed:
                _LOG.warning("external_keys.%s_failed error_type=%s", what, type(exc).__name__)
            else:
                _LOG.info("external_keys.%s_recovered", what)

    # ── 지표 ──────────────────────────────────────────────────────────────

    def exposition(self, prefix: str) -> bytes:
        """Prometheus 노출 텍스트. 이 프로세스가 센 것이고 키 번호는 없다."""
        if not isinstance(prefix, str) or _PREFIX.fullmatch(prefix) is None:
            raise ValueError("prefix는 ^[a-z][a-z0-9_]*$ 형식이어야 합니다")
        checks, ready = f"{prefix}_public_api_key_checks_total", f"{prefix}_public_api_key_ready"
        now = self._now
        fresh = now is not None and self._monotonic() - now.read_at <= MAX_STALE_SECONDS
        return ("\n".join([
            f"# HELP {checks} Public API key checks, by result.",
            f"# TYPE {checks} counter",
            *(f'{checks}{{result="{name}"}} {count}' for name, count in self._results.items()),
            f"# HELP {ready} 1 if the key list was read recently enough to accept public API keys.",
            f"# TYPE {ready} gauge",
            f"{ready} {int(fresh)}",
        ]) + "\n").encode()


def _key(row: Any) -> _Key:
    name = str(row.key_id)
    scopes = frozenset(scope for scope in row.scopes if scope.startswith(EXTERNAL_SCOPE_PREFIX))
    return _Key(
        row.key_id, row.key_hash,
        Caller(EXTERNAL, name, scopes, f"external:{name}") if scopes else None,
        math.inf if row.expires_at is None else row.expires_at.timestamp(),
        row.per_minute, row.per_day,
        None if row.sites is None else frozenset(row.sites),
    )


async def _bound(conn: AsyncConnection) -> None:
    await conn.execute(text(
        "SELECT set_config('statement_timeout', '3000', true), set_config('lock_timeout', '2000', true)"
    ))


def _window_sum(old: Any, new: Any, had: Any, add: Any) -> Any:
    """같은 창이면 더하고, 새 창이면 새로 시작하고, 지난 창의 늦은 값은 버린다."""
    return case((old == new, had + add), (old < new, add), else_=had)


def _windows(moment: float) -> tuple[date, datetime]:
    minute = datetime.fromtimestamp(moment - moment % 60, UTC)
    return datetime.fromtimestamp(moment, KST).date(), minute


def _next_day(day: date) -> float:
    return datetime.combine(day + timedelta(days=1), datetime.min.time(), KST).timestamp()


def _site_of(value: str | None) -> str | None:
    """``Origin``이나 ``Referer``에서 사이트 부분만. 읽을 수 없으면 ``None``."""
    if not value:
        return None
    match = re.match(r"https?://[^/?#\\]+", value, re.IGNORECASE)
    if match is None:
        return None
    try:
        return normalize_site(match.group())
    except ValueError:
        return None
