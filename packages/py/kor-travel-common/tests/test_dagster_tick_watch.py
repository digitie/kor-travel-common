# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""공용 plane tick 정지 판정 — Manager plane watchdog 규칙의 순수 부분."""

import pytest

from kortravelcommon.dagster_tick_watch import (
    InstigatorTicks,
    active_instigators,
    location_tick_silences,
    schedules_needing_backfill,
)

RULE = {"activity_lookback_hours": 24, "min_silence_minutes": 30, "cadence_multiplier": 3}
T0 = 1_000_000.0


def _sensor(name, last, *, location="weather", interval=60.0, status="RUNNING"):
    return InstigatorTicks(location, name, "SENSOR", status, last, min_gap_seconds=interval)


def _schedule(name, last, *, location="weather", min_gap=300.0, max_gap=300.0, status="RUNNING"):
    return InstigatorTicks(location, name, "SCHEDULE", status, last, min_gap, max_gap)


def test_location_stalls_after_floor_and_clears_on_resume() -> None:
    # 2026-11-19 odroid weather: 60초 sensor × 3 < 30분 → 임계 30분.
    items = [_sensor("recovery", T0), _schedule("forecast", T0 - 100)]
    [quiet] = location_tick_silences(items, T0 + 28 * 60, **RULE)
    assert quiet.threshold_seconds == 1800 and not quiet.stalled
    [stalled] = location_tick_silences(items, T0 + 31 * 60, **RULE)
    assert stalled.stalled and stalled.last_tick == T0 and stalled.active_instigators == 2
    resumed = [_sensor("recovery", T0 + 31 * 60), _schedule("forecast", T0 - 100)]
    [again] = location_tick_silences(resumed, T0 + 32 * 60, **RULE)
    assert not again.stalled


def test_cadence_multiplier_dominates_for_slow_locations() -> None:
    items = [_schedule("daily", T0, min_gap=3 * 3600.0, max_gap=21 * 3600.0)]
    [state] = location_tick_silences(items, T0 + 3600, **RULE)
    assert state.threshold_seconds == 9 * 3600


def test_sensor_without_interval_uses_dagster_default_and_unknown_cron_is_skipped() -> None:
    items = [InstigatorTicks("a", "s", "SENSOR", "RUNNING", T0)]
    assert items[0].expected_interval == 30.0
    unknown = [_schedule("odd", T0, location="b", min_gap=None, max_gap=None)]
    assert location_tick_silences(unknown, T0 + 10**6, **RULE) == []


def test_stopped_outside_lookback_is_inactive_but_ticking_stopped_is_active() -> None:
    old = _schedule("old", 0.0, status="STOPPED")
    assert active_instigators([old], 10 * 86400, 24) == []
    ticking = _schedule("live", 100.0, status="STOPPED")
    assert active_instigators([ticking], 200.0, 24) == [ticking]
    never = _schedule("never", None)
    assert active_instigators([never], 200.0, 24) == []


def test_locations_are_judged_separately_and_sorted() -> None:
    items = [_sensor("x", T0, location="z"), _sensor("y", T0 - 3600, location="a")]
    states = location_tick_silences(items, T0 + 60, **RULE)
    assert [state.location for state in states] == ["a", "z"]
    assert [state.stalled for state in states] == [True, False]


def test_backfill_for_windows_longer_than_the_feed() -> None:
    daily = _schedule("daily", 1.0, location="loc", min_gap=86400.0, max_gap=86400.0)
    now = 10 * 86400.0
    kwargs = {"cycles": 3, "grace_minutes": 30, "lookback_hours": 24}
    assert schedules_needing_backfill([daily, daily], now, now - 12 * 3600, **kwargs) == [
        ("loc", "daily")
    ]
    short = _schedule("five", now - 60, location="loc")
    assert schedules_needing_backfill([short], now, now - 12 * 3600, **kwargs) == []
    sensor = _sensor("s", now - 60, location="loc")
    assert schedules_needing_backfill([sensor], now, now - 10**6, **kwargs) == []


@pytest.mark.parametrize(
    "kwargs",
    [
        {"type": ""},
        {"last_tick": float("nan")},
        {"min_gap_seconds": -1},
        {"max_gap_seconds": True},
    ],
)
def test_rejects_bad_observations(kwargs) -> None:
    base = {"location": "l", "name": "n", "type": "SENSOR", "status": "RUNNING", "last_tick": 1.0}
    with pytest.raises(ValueError):
        InstigatorTicks(**(base | kwargs))


def test_rejects_bad_rules() -> None:
    with pytest.raises(ValueError):
        location_tick_silences([], T0, activity_lookback_hours=24, min_silence_minutes=0,
                               cadence_multiplier=3)
    with pytest.raises(ValueError):
        schedules_needing_backfill([], T0, T0, cycles=0, grace_minutes=1, lookback_hours=24)
    with pytest.raises(ValueError):
        schedules_needing_backfill([], T0, T0, cycles=1, grace_minutes=-1, lookback_hours=24)
    with pytest.raises(ValueError):
        active_instigators([], T0, 0)


def test_other_instigator_types_are_active_without_interval() -> None:
    auto = InstigatorTicks("loc", "amp", "AUTO_MATERIALIZE", "RUNNING", T0)
    assert auto.expected_interval is None
    assert location_tick_silences([auto], T0 + 10**6, **RULE) == []
    sensor = InstigatorTicks("loc", "s", "SENSOR", "RUNNING", T0, min_gap_seconds=0)
    [state] = location_tick_silences([auto, sensor], T0 + 60, **RULE)
    assert state.active_instigators == 2 and state.threshold_seconds == 1800
