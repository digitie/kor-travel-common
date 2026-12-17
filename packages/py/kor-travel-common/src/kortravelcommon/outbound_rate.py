# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-concierge@6944497 backend/ktc/etl/gemini_rate_limiter.py
# Derived-From: acquire, GeminiQuotaExceeded, GeminiQuotaBusy
# Modified: 2026-12-17 — 공급자·키를 행 키(text)로, 한도·하루 경계 시각대를 `RateLimits`로 주입하고
#   판정을 순수 함수(`admit`)로 분리했다. 표는 ORM 대신 `rate_state_ddl`로 만든다.
"""나가는 호출의 분당 요청(RPM)·분당 토큰(TPM)·일일 요청(RPD) 입장 허가(PostgreSQL 행 하나).

여러 프로세스(API·worker·Dagster run)가 같은 외부 API 키를 나눠 쓸 때, 키마다 DB 행 하나를
`FOR UPDATE`로 잠그고 카운터를 갱신한다. 행 lock은 카운터를 고치는 짧은 transaction 동안만이다 —
**외부 호출 자체를 직렬화하지 않고 입장만 센다.**

- 분 창(RPM·TPM)이 가득 차면 창이 풀릴 때까지 기다린다. `max_wait_seconds`를 주면 그 안에 자리가
  없을 때 `RateBusy`(0이면 즉시 — 대화형 경로용). 대기 반복 상한(`max_wait_loops`, 기본 120)을 다
  쓰면 `RateExhausted`다.
- 일일 한도(RPD)를 넘으면 `RateExhausted`. 하루는 `RateLimits.day_tz`의 자정에 바뀐다(Gemini는
  미국 태평양 시각).
- 호출 하나의 추정 토큰이 TPM보다 크면 어느 창에도 들어가지 않으므로 바로 `RateExhausted`다.
- 분 창은 첫 입장 시각부터 60초 고정 창이다(슬라이딩 아님). 창 경계에서 최대 2×RPM이 1분 안에
  나갈 수 있다 — 공급자 한도보다 조금 낮게 잡는다.

한계: 입장 뒤 공급자 쪽 재시도(HTTP 재전송)는 세지 않는다. 재시도 루프 **안에서** 시도마다
`acquire`를 부르거나 한도를 낮춘다. 토큰은 추정치다(실제 사용량으로 정정하지 않는다).

`admit`은 DB 없이 쓰는 순수 판정이다(시험·단일 프로세스용).
"""

from __future__ import annotations

import asyncio
import math
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, tzinfo
from typing import Any

__all__ = [
    "Admission",
    "PgRateLimiter",
    "RateBusy",
    "RateExhausted",
    "RateLimits",
    "RateWindow",
    "admit",
    "rate_state_ddl",
]

_WINDOW_SECONDS = 60.0
_IDENT = re.compile(r"[a-z_][a-z0-9_]{0,62}")


class RateExhausted(RuntimeError):
    """일일 한도 소진(또는 호출 하나가 TPM보다 큼). 다음 날까지 다시 시도해도 같다."""


class RateBusy(RuntimeError):
    """분 창이 가득 차 `max_wait_seconds` 안에 자리를 얻지 못했다. 잠시 뒤에는 될 수 있다."""

    def __init__(self, message: str, *, retry_after: float) -> None:
        super().__init__(message)
        self.retry_after = retry_after


@dataclass(frozen=True)
class RateLimits:
    rpm: int
    tpm: int
    rpd: int
    day_tz: tzinfo = UTC

    def __post_init__(self) -> None:
        for name in ("rpm", "tpm", "rpd"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name}는 1 이상의 정수여야 합니다.")


@dataclass(frozen=True)
class RateWindow:
    """행 하나의 상태. `minute_start`는 aware UTC, `day`는 `day_tz` 날짜 `YYYY-MM-DD`."""

    minute_start: datetime
    minute_count: int = 0
    minute_tokens: int = 0
    day: str = ""
    day_count: int = 0


@dataclass(frozen=True)
class Admission:
    admitted: bool
    window: RateWindow
    wait_seconds: float = 0.0
    exhausted: bool = False


def _aware(moment: datetime) -> datetime:
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)


def admit(window: RateWindow, *, now: datetime, tokens: int, limits: RateLimits) -> Admission:
    """입장 판정. 들어가면 카운터를 올린 새 창을, 아니면 기다릴 초 또는 소진을 돌려준다."""
    if type(tokens) is not int or tokens < 0:
        raise ValueError("tokens는 0 이상의 정수여야 합니다.")
    now = _aware(now)
    day = now.astimezone(limits.day_tz).strftime("%Y-%m-%d")
    if window.day != day:
        window = replace(window, day=day, day_count=0)
    age = (now - _aware(window.minute_start)).total_seconds()
    if age >= _WINDOW_SECONDS or age < -_WINDOW_SECONDS:
        # 한 창보다 먼 미래의 창 시작(DB 시계 되감김·옮긴 행)은 새 창으로 — 대기는 최대 한 창이다.
        window = replace(window, minute_start=now, minute_count=0, minute_tokens=0)
        age = 0.0
    # 창 시작이 조금 뒤면(한 창 이내) 새로 열지 않고 방금 열린 창으로 센다 — 시계가 늦은 쪽이
    # 카운터를 지우고 한도를 넘지 않게.
    age = max(age, 0.0)
    if tokens > limits.tpm or window.day_count >= limits.rpd:
        return Admission(False, window, exhausted=True)
    if window.minute_count < limits.rpm and window.minute_tokens + tokens <= limits.tpm:
        return Admission(
            True,
            replace(
                window,
                minute_count=window.minute_count + 1,
                minute_tokens=window.minute_tokens + tokens,
                day_count=window.day_count + 1,
            ),
        )
    return Admission(False, window, wait_seconds=max(1.0, _WINDOW_SECONDS - age + 0.5))


def rate_state_ddl(table: str) -> str:
    """입장 카운터 표 DDL(멱등). migration에서 실행한다. `table`은 소문자 식별자(schema 한정 가능)."""
    _check_table(table)
    return (
        f"CREATE TABLE IF NOT EXISTS {table} (\n"
        "  key text PRIMARY KEY,\n"
        "  minute_start timestamptz NOT NULL,\n"
        "  minute_count integer NOT NULL DEFAULT 0,\n"
        "  minute_tokens bigint NOT NULL DEFAULT 0,\n"
        "  day text NOT NULL DEFAULT '',\n"
        "  day_count integer NOT NULL DEFAULT 0\n"
        ")"
    )


def _check_table(table: str) -> None:
    parts = table.split(".") if isinstance(table, str) else []
    if not 1 <= len(parts) <= 2 or not all(_IDENT.fullmatch(part) for part in parts):
        raise ValueError("table은 소문자 SQL 식별자(schema.table 가능)여야 합니다.")


class PgRateLimiter:
    """`rate_state_ddl(table)` 표를 쓰는 입장 제한기.

    `session_factory`는 `async_sessionmaker`(호출마다 새 session)다. 키(공급자·API 키 별칭)마다
    행 하나다 — API 키 값 자체를 키로 쓰지 않는다. 시각은 기본으로 DB(`clock_timestamp()`)에서 읽어
    프로세스 사이 시계 차이가 판정에 들어가지 않는다. `clock`은 시험용 주입이다.
    """

    def __init__(
        self,
        session_factory: Callable[[], Any],
        *,
        table: str,
        limits: RateLimits,
        clock: Callable[[], datetime] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        max_wait_loops: int = 120,
    ) -> None:
        _check_table(table)
        if type(max_wait_loops) is not int or max_wait_loops < 1:
            raise ValueError("max_wait_loops는 1 이상의 정수여야 합니다.")
        self._factory = session_factory
        self._table = table
        self._limits = limits
        self._clock = clock
        self._sleep = sleep
        self._max_wait_loops = max_wait_loops

    async def acquire(
        self, key: str, *, tokens: int = 0, max_wait_seconds: float | None = None
    ) -> None:
        """입장 하나를 예약한다(commit으로 확정). 소진이면 `RateExhausted`, 대기 한도면 `RateBusy`."""
        from sqlalchemy import text

        if not isinstance(key, str) or not key:
            raise ValueError("key는 비어 있지 않은 문자열이어야 합니다.")
        if max_wait_seconds is not None and (
            isinstance(max_wait_seconds, bool)
            or not isinstance(max_wait_seconds, (int, float))
            or not math.isfinite(max_wait_seconds)
            or max_wait_seconds < 0
        ):
            raise ValueError("max_wait_seconds는 0 이상의 유한한 수여야 합니다.")
        if type(tokens) is not int or tokens < 0:
            raise ValueError("tokens는 0 이상의 정수여야 합니다.")
        if tokens > self._limits.tpm:
            raise RateExhausted(
                f"{key}: 호출 하나의 추정 토큰({tokens})이 분당 한도({self._limits.tpm})보다 크다"
            )
        table = self._table
        waited = 0.0
        for _ in range(self._max_wait_loops):
            async with self._factory() as session, session.begin():
                now = (
                    self._clock()
                    if self._clock is not None
                    else (await session.execute(text("SELECT clock_timestamp()"))).scalar_one()
                )
                await session.execute(
                    text(
                        f"INSERT INTO {table} (key, minute_start) VALUES (:key, :now) "
                        "ON CONFLICT (key) DO NOTHING"
                    ),
                    {"key": key, "now": now},
                )
                row = (
                    await session.execute(
                        text(
                            f"SELECT minute_start, minute_count, minute_tokens, day, day_count "
                            f"FROM {table} WHERE key = :key FOR UPDATE"
                        ),
                        {"key": key},
                    )
                ).one()
                result = admit(
                    RateWindow(row[0], row[1], row[2], row[3], row[4]),
                    now=now,
                    tokens=tokens,
                    limits=self._limits,
                )
                window = result.window
                await session.execute(
                    text(
                        f"UPDATE {table} SET minute_start = :minute_start, "
                        "minute_count = :minute_count, minute_tokens = :minute_tokens, "
                        "day = :day, day_count = :day_count WHERE key = :key"
                    ),
                    {
                        "key": key,
                        "minute_start": window.minute_start,
                        "minute_count": window.minute_count,
                        "minute_tokens": window.minute_tokens,
                        "day": window.day,
                        "day_count": window.day_count,
                    },
                )
            if result.admitted:
                return
            if result.exhausted:
                raise RateExhausted(f"{key}: 일일 한도({self._limits.rpd}) 소진 — {window.day}")
            wait = result.wait_seconds
            if max_wait_seconds is not None and waited + wait > max_wait_seconds:
                raise RateBusy(
                    f"{key}: 분 창(RPM/TPM)이 가득 찼다 — 다음 창까지 약 {wait:.0f}초",
                    retry_after=wait,
                )
            await self._sleep(wait)
            waited += wait
        # 무한 대기(`max_wait_seconds=None`) 경로가 반복 상한을 다 썼다 — 원식처럼 소진으로 본다
        # (일괄 작업이 다음 날로 미룬다).
        raise RateExhausted(f"{key}: 입장 대기 반복 상한({self._max_wait_loops})을 넘었다")
