# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""기존 소비자의 정체 시계와 선택형 회수 위치의 호환성을 검사한다."""

import json
import threading

import pytest
from dagster import build_sensor_context

import kortravelcommon.dagster as recovery
from kortravelcommon.dagster import ReconcileTick, reconciliation_sensor
from kortravelcommon.stall import StallClock, format_stall_alert

_LEGACY = (
    'stall:{"key":"recovery","first_failed_at":10.0,'
    '"last_failure":"RuntimeError","alerted_at":10.0}'
)


def _sensor(callback, **kwargs):
    return reconciliation_sensor(
        name="recovery",
        required_resource_keys=set(),
        reconcile=callback,
        with_consumer_cursor=True,
        **kwargs,
    )


def _tick(sensor, cursor=None):
    return sensor.evaluate_tick(build_sensor_context(cursor=cursor))


def test_legacy_bytes_and_weather_reader_then_upgrade(monkeypatch):
    monkeypatch.setattr(recovery, "wall_clock", lambda: 10.0)

    def broken(context):
        raise RuntimeError

    sensor = reconciliation_sensor(
        name="recovery",
        required_resource_keys=set(),
        reconcile=broken,
        on_stall=lambda *_: None,
        stall_after_seconds=0,
    )
    cursor = _tick(sensor).cursor
    assert cursor.encode() == _LEGACY.encode()
    clock = StallClock.from_dict(json.loads(cursor.removeprefix("stall:")))
    assert clock == StallClock("recovery", 10, "RuntimeError", 10)
    seen = []

    def recover(context, tick):
        seen.append(tick)
        return 1, "다음"

    first = _tick(_sensor(recover), cursor)
    assert first.cursor.startswith("reconcile-v1:")
    _tick(_sensor(recover), first.cursor)
    _tick(_sensor(recover), "stall:null")
    assert seen == [
        ReconcileTick(clock, None),
        ReconcileTick(None, "다음"),
        ReconcileTick(None, None),
    ]


def test_budgeted_callback_round_trip_preserve_and_clear():
    seen = []
    position = "가" * 1024
    results = iter([(5, position), 0, (0, None), 0])

    def recover(context, remaining, tick):
        assert 0 < remaining() <= 5
        seen.append(tick.consumer_cursor)
        return next(results)

    sensor = _sensor(recover, budget_seconds=5)
    cursor = None
    for _ in range(4):
        cursor = _tick(sensor, cursor).cursor
    assert seen == [None, position, position, None]


@pytest.mark.parametrize("invalid", [(0, "x" * 1025), (0, {}), (-1, "new"), (True, None)])
def test_invalid_result_does_not_advance_position(monkeypatch, invalid):
    monkeypatch.setattr(recovery, "wall_clock", lambda: 25.0)
    start = _tick(_sensor(lambda *_: (1, "saved"))).cursor
    with pytest.raises(ValueError):
        _tick(_sensor(lambda *_: invalid), start)
    alerts = []
    failed = _tick(
        _sensor(
            lambda *_: invalid,
            on_stall=lambda context, clock: alerts.append(clock),
            stall_after_seconds=0,
        ),
        start,
    )
    assert alerts == [StallClock("recovery", 25, "ValueError")]
    seen = []

    def recovered(context, tick):
        seen.append(tick)
        return 0

    success = _tick(_sensor(recovered), failed.cursor)
    _tick(_sensor(recovered), success.cursor)
    assert seen == [
        ReconcileTick(StallClock("recovery", 25, "ValueError", 25), "saved"),
        ReconcileTick(None, "saved"),
    ]


def test_deadline_cannot_commit_late_position():
    start = _tick(_sensor(lambda *_: (0, "saved"))).cursor
    release = threading.Event()

    def late(context, remaining, tick):
        release.wait(5)
        return 1, "too late"

    try:
        failed = _tick(_sensor(late, budget_seconds=0.05, on_stall=lambda *_: None), start)
    finally:
        release.set()

    def check(context, tick):
        assert tick.consumer_cursor == "saved"
        assert tick.clock.last_failure == "DeadlineExceeded"
        return 0

    _tick(_sensor(check), failed.cursor)


@pytest.mark.parametrize(
    "state",
    [
        {},
        {"consumer_cursor": "x" * 1025, "clock": None},
        {"consumer_cursor": False, "clock": None},
        {"consumer_cursor": "saved", "clock": {**json.loads(_LEGACY[6:]), "extra": 1}},
    ],
)
def test_damaged_cursor_restarts_without_weakening_clock_validation(state):
    def recover(context, tick):
        assert tick == ReconcileTick(None, None)
        return 0, "resumed"

    result = _tick(_sensor(recover), "reconcile-v1:" + json.dumps(state))
    assert "resumed" in result.cursor


def test_stall_message_uses_utc_and_is_one_line_even_after_clock_rollback():
    clock = StallClock("recovery", 10, "DatabaseError:08006")
    assert format_stall_alert("STALLED", clock, 15.9) == (
        "STALLED key=recovery first_failed_at=1970-01-01T00:00:10+00:00 "
        "stalled_seconds=5 last_failure=DatabaseError:08006"
    )
    line = format_stall_alert("STALLED", StallClock("key", 10, "A\nB"), 5)
    assert "stalled_seconds=0" in line and len(line.splitlines()) == 1
