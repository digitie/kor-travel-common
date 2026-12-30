# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: kor-travel-map@b4489a1d7 packages/kor-travel-map-dagster/tests/test_stall_watchdog.py
# 원천 경로를 정확히 보존하는 출처 주석은 한 줄 길이 예외다.
# ruff: noqa: E501
# Modified: 2026-12-17 — pytest-asyncio 없이 asyncio.run으로 돌리고 표시기 주입·인자 검증 시험을 더했다.
"""진척 없이 멈춘 asyncio 블록의 진단 — 2026-10-23 Map MCST 3.5시간 무이벤트."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from kortravelcommon.stall import StallClock, format_stall_alert
from kortravelcommon.stall_watchdog import (
    ActivityMarker,
    stall_watchdog,
    track_sqlalchemy_statements,
)


class _Log:
    def __init__(self) -> None:
        self.warnings: list[str] = []

    def warning(self, msg: str, *args: Any) -> None:
        self.warnings.append(msg % args)


async def _never_finishes(event: asyncio.Event) -> None:
    await event.wait()


def test_dumps_task_stacks_once_when_io_stops() -> None:
    log = _Log()

    async def scenario():
        event = asyncio.Event()
        stuck = asyncio.create_task(_never_finishes(event), name="stuck")
        async with stall_watchdog(
            log, stall_after_seconds=0.03, poll_seconds=0.01, io_bytes=lambda: 7,
            marker=ActivityMarker(), label="적재 step",
        ):
            await asyncio.sleep(0.15)
        event.set()
        await stuck

    asyncio.run(scenario())
    assert len(log.warnings) == 1
    assert "진척 신호" in log.warnings[0] and "적재 step" in log.warnings[0]
    assert "_never_finishes" in log.warnings[0]


def test_silent_while_io_moves() -> None:
    log = _Log()
    counter = iter(range(10_000))

    async def scenario():
        async with stall_watchdog(
            log, stall_after_seconds=0.03, poll_seconds=0.01, io_bytes=lambda: next(counter)
        ):
            await asyncio.sleep(0.15)

    asyncio.run(scenario())
    assert log.warnings == []


def test_activity_marks_count_as_progress_without_file_io() -> None:
    log = _Log()
    marker = ActivityMarker()

    async def scenario():
        async with stall_watchdog(
            log, stall_after_seconds=0.5, poll_seconds=0.01, io_bytes=lambda: 7, marker=marker
        ):
            for _ in range(30):
                marker.mark()
                await asyncio.sleep(0.005)

    asyncio.run(scenario())
    assert log.warnings == []


def test_one_warning_per_stall_rearms_after_progress_and_is_capped() -> None:
    log = _Log()
    value = [0]

    async def scenario():
        async with stall_watchdog(
            log, stall_after_seconds=0.02, poll_seconds=0.01, io_bytes=lambda: value[0],
            marker=ActivityMarker(), max_warnings=2,
        ):
            await asyncio.sleep(0.15)
            assert len(log.warnings) == 1
            for _ in range(4):
                value[0] += 1
                await asyncio.sleep(0.15)

    asyncio.run(scenario())
    assert len(log.warnings) == 2


def test_db_statements_mark_activity() -> None:
    from sqlalchemy import create_engine, text

    marker = ActivityMarker()
    track_sqlalchemy_statements(marker)
    track_sqlalchemy_statements(marker)  # 두 번 걸어도 한 번이다.
    engine = create_engine("sqlite://")
    with engine.connect() as conn:
        conn.execute(text("select 1"))
        once = marker.snapshot()
        conn.execute(text("select 1"))
    engine.dispose()
    assert once == 1 and marker.snapshot() == 2


_PROC_IO_PROBE = """
import json
import os
import threading

from kortravelcommon.stall_watchdog import process_io_bytes

idle = [process_io_bytes() for _ in range(6)]
fd = os.open("/dev/zero", os.O_RDONLY)
os.read(fd, 4096)
os.close(fd)
seen = {"idle": idle, "after_read": process_io_bytes(), "threads": threading.active_count()}
print(json.dumps(seen))
"""


def test_reading_proc_io_does_not_count_as_progress() -> None:
    """관측이 관측값을 움직이면 감시는 영원히 울리지 않는다.

    스레드가 하나뿐인 하위 프로세스에서 잰다. ``/proc/self/io``는 프로세스 전체를 세는데, pytest-xdist
    worker에서는 수신 스레드가 다음 시험 묶음을 파이프로 읽으며 ``rchar``를 늘린다.
    """
    # 건너뛸지는 제품 함수와 따로 정한다. 읽을 수 있는데 None이면 관측이 깨진 것이라 실패해야 한다.
    try:
        Path("/proc/self/io").read_bytes()
    except OSError:
        pytest.skip("/proc/self/io 없음")
    probe = subprocess.run(
        [sys.executable, "-c", _PROC_IO_PROBE],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    seen = json.loads(probe.stdout)
    first = seen["idle"][0]
    assert first is not None
    assert seen["threads"] == 1
    assert seen["idle"] == [first] * 6
    # 상수를 돌려줘도 통과하지 않게, 실제로 읽은 만큼만 움직이는지도 본다.
    assert seen["after_read"] == first + 4096


def test_log_failure_does_not_fail_the_block() -> None:
    class _Broken:
        def warning(self, msg: str, *args: Any) -> None:
            raise RuntimeError("event log down")

    async def scenario():
        async with stall_watchdog(
            _Broken(), stall_after_seconds=0.02, poll_seconds=0.01, io_bytes=lambda: 1,
            marker=ActivityMarker(),
        ):
            await asyncio.sleep(0.08)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "kwargs",
    [
        {"stall_after_seconds": 0},
        {"poll_seconds": float("inf")},
        {"poll_seconds": True},
        {"max_warnings": 0},
        {"max_warnings": 1.0},
    ],
)
def test_rejects_bad_arguments(kwargs) -> None:
    async def scenario():
        async with stall_watchdog(None, **kwargs):
            pass

    with pytest.raises(ValueError):
        asyncio.run(scenario())


def test_watchdog_failure_does_not_fail_the_block() -> None:
    class _BrokenMarker(ActivityMarker):
        def snapshot(self) -> int:
            raise RuntimeError("marker broken")

    async def scenario():
        async with stall_watchdog(
            _Log(), stall_after_seconds=0.02, poll_seconds=0.01, io_bytes=lambda: 1,
            marker=_BrokenMarker(),
        ):
            await asyncio.sleep(0.05)
        return "done"

    assert asyncio.run(scenario()) == "done"


@pytest.mark.parametrize("first", [-1e12, -1e308, 1e308])
def test_stall_alert_outside_utc_range_is_one_line(first):
    clock = StallClock("recovery", first, "A\nB")
    assert format_stall_alert("STALLED", clock, 1e308) == (
        "STALLED key=recovery first_failed_at=unknown stalled_seconds=unknown last_failure=A B"
    )


@pytest.mark.parametrize("now", [float("nan"), float("inf"), -float("inf")])
def test_stall_alert_still_validates_now_outside_utc_range(now):
    with pytest.raises(ValueError, match="now"):
        format_stall_alert("STALLED", StallClock("recovery", -1e12, "Timeout"), now)


def test_stall_alert_only_handles_timestamp_range_errors() -> None:
    clock = StallClock("recovery", -1e12, "Timeout")
    with patch("kortravelcommon.stall.datetime") as dates:
        dates.fromtimestamp.side_effect = OSError
        assert "first_failed_at=unknown stalled_seconds=unknown" in format_stall_alert(
            "STALLED", clock, 15
        )
        dates.fromtimestamp.side_effect = RuntimeError
        with pytest.raises(RuntimeError):
            format_stall_alert("STALLED", clock, 15)
