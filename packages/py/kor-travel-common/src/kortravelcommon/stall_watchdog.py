# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7 packages/kor-travel-map-dagster/src/kortravelmap/dagster/stall_watchdog.py
# Derived-From: kor-travel-map@b4489a1d7 src/kortravelmap/core/activity.py (ActivityMarker)
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — 진척 신호 표시기를 인스턴스로 주입받고 DB 문장 표시를 선택 함수로 분리했다.
"""asyncio 블록이 진척 신호 없이 멈추면 모든 task 스택을 경고 로그로 남긴다(진단 전용).

2026-10-23 Map MCST 적재 run이 3시간 반 동안 이벤트 0건으로 STARTED에 머물렀다. 프로세스는
살아 있었고 이벤트 루프는 ``select``에서 쉬고 있었다 — I/O가 아닌 무언가를 영원히 await했다.
py-spy는 coroutine 스택을 보여 주지 않는다. 이 감시는 진척 신호가 ``stall_after_seconds`` 동안
그대로면 task 스택을 WARNING으로 남긴다.

진척 신호는 둘이다.

- 파일 I/O 바이트(``/proc/self/io``의 ``rchar + wchar``). 소켓 송수신은 세지 않는다.
- ``ActivityMarker`` 표시. 상류 HTTP 왕복·DB 문장처럼 **일을 한 자리**가 ``mark()``한다. 파일
  I/O만 보면 소켓으로 수만 번 일하는 run도 멈춤으로 오탐한다(Map 첫 판 #1357).
  ``track_sqlalchemy_statements(marker)``는 모든 SQLAlchemy Engine 문장을 표시한다 — code location
  import 시점(step 프로세스마다 실행되는 자리)에 한 번 부른다.

경고는 멈춤 한 번에 한 번(진척이 다시 보이면 재무장), 블록 하나에 최대 ``max_warnings``번이다.
run을 실패시키거나 취소하지 않는다(감시 자체의 오류도 로그만 남긴다). 센서 회수 실패의 정체 시계는 별개
모듈 ``kortravelcommon.stall``이다. ``/proc/self/io``가 없으면 표시만 본다. 로그에는 task 스택
(코드 위치·지역 변수 없음)만 실린다.
"""

from __future__ import annotations

import asyncio
import io
import itertools
import logging
import math
import threading
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from typing import Any

#: 이 시간 동안 진척 신호가 그대로면 멈춤으로 본다. 상류 호출 하나의 read 상한보다 충분히 길게 잡는다.
DEFAULT_STALL_AFTER_SECONDS = 900.0
_STACK_LIMIT = 40
_MAX_TASKS = 50
_LOGGER = logging.getLogger(__name__)


class ActivityMarker:
    """프로세스 단위 진척 표시. 값의 의미는 "바뀌었는가"뿐이다."""

    def __init__(self) -> None:
        self._counter = itertools.count(1)
        self._last = 0

    def mark(self, *_args: Any, **_kwargs: Any) -> None:
        """일을 한 번 했다고 표시한다(``itertools.count``는 GIL 아래 원자적이다)."""
        self._last = next(self._counter)

    def snapshot(self) -> int:
        return self._last


#: 앱이 따로 만들지 않을 때 쓰는 프로세스 기본 표시기.
activity = ActivityMarker()


class _ProcIo:
    """``/proc/self/io``를 읽는 것 자체가 ``rchar``를 늘리므로 이전 읽기의 누계를 뺀다.

    빼지 않으면 감시가 매 poll마다 "움직였다"고 보고 영원히 울리지 않는다(Map 적대 리뷰 실측:
    호출마다 +106).
    """

    def __init__(self) -> None:
        self._self_read = 0
        self._lock = threading.Lock()

    def __call__(self) -> int | None:
        # 읽기와 누계 갱신을 한 lock 안에서 한다. 아니면 동시 poll 하나가 거짓 "움직임"을 본다.
        with self._lock:
            try:
                with open("/proc/self/io", "rb") as handle:
                    raw = handle.read()
            except OSError:
                return None
            already = self._self_read
            self._self_read += len(raw)
        fields = dict(line.split(b":", 1) for line in raw.splitlines() if b":" in line)
        try:
            return int(fields[b"rchar"]) + int(fields[b"wchar"]) - already
        except (KeyError, ValueError):
            return None


#: 이 프로세스의 파일 I/O 바이트(소켓 제외). 없으면 None.
process_io_bytes = _ProcIo()


def track_sqlalchemy_statements(marker: ActivityMarker = activity) -> None:
    """모든 SQLAlchemy Engine(async engine의 sync 쪽 포함) 문장 실행을 ``marker``에 표시한다.

    asyncpg 소켓 I/O는 ``rchar``에 잡히지 않는다. 여러 번 불러도 한 번만 건다.
    """
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    if not event.contains(Engine, "before_cursor_execute", marker.mark):
        event.listen(Engine, "before_cursor_execute", marker.mark)


def _task_dump(current: asyncio.Task[Any] | None) -> str:
    tasks = [task for task in asyncio.all_tasks() if task is not current]
    out = io.StringIO()
    out.write(f"task {len(tasks)}개")
    if len(tasks) > _MAX_TASKS:
        out.write(f"(앞 {_MAX_TASKS}개만)")
    out.write("\n")
    for task in tasks[:_MAX_TASKS]:
        task.print_stack(limit=_STACK_LIMIT, file=out)
    return out.getvalue()


def _positive(value: object, name: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError(f"{name}는 유한한 양수여야 합니다.")
    return float(value)


@asynccontextmanager
async def stall_watchdog(
    log: Any = None,
    *,
    stall_after_seconds: float = DEFAULT_STALL_AFTER_SECONDS,
    poll_seconds: float = 30.0,
    max_warnings: int = 3,
    marker: ActivityMarker = activity,
    io_bytes: Callable[[], int | None] = process_io_bytes,
    clock: Callable[[], float] = time.monotonic,
    label: str = "작업",
) -> AsyncIterator[None]:
    """블록이 도는 동안 진척 정지를 감시한다.

    ``log``는 ``warning(msg, *args)``를 가진 logger(보통 Dagster ``context.log``). None이면 모듈 logger.
    """
    stall_after_seconds = _positive(stall_after_seconds, "stall_after_seconds")
    poll_seconds = _positive(poll_seconds, "poll_seconds")
    if type(max_warnings) is not int or max_warnings < 1:
        raise ValueError("max_warnings는 1 이상 정수여야 합니다.")
    logger: Any = _LOGGER if log is None else log

    def progress() -> tuple[int | None, int]:
        return io_bytes(), marker.snapshot()

    async def watch() -> None:
        try:
            await observe()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 — 감시 실패가 작업을 실패시키면 안 된다
            _LOGGER.exception("stall watchdog 감시 실패 — 이 블록의 감시를 멈춘다")

    async def observe() -> None:
        last = progress()
        moved_at = clock()
        reported = False
        warnings = 0
        while warnings < max_warnings:
            await asyncio.sleep(poll_seconds)
            now = progress()
            if now != last:
                last, moved_at, reported = now, clock(), False
                continue
            idle = clock() - moved_at
            if not reported and idle >= stall_after_seconds:
                reported = True
                warnings += 1
                try:
                    logger.warning(
                        "%s: %.0f초 동안 진척 신호(파일 I/O·표시된 작업) 없이 멈춰 있다(%d/%d) "
                        "— asyncio task 스택:\n%s",
                        label,
                        idle,
                        warnings,
                        max_warnings,
                        _task_dump(asyncio.current_task()),
                    )
                except Exception:  # noqa: BLE001 — 진단이 작업 결과를 바꾸면 안 된다
                    _LOGGER.exception("stall watchdog 로그 실패")

    watcher = asyncio.create_task(watch(), name="kortravelcommon-stall-watchdog")
    try:
        yield
    finally:
        watcher.cancel()
        with suppress(asyncio.CancelledError):
            await watcher
