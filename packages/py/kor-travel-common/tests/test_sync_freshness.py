# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 정지·신선도 판정: 임계·건너뜀·기준 시각·상태 판정과 앱별 채택 꼴, 속성 시험."""

from __future__ import annotations

import random
import typing
from datetime import UTC, datetime, timedelta, timezone

import pytest

from kortravelcommon.sync_freshness import (
    DEFAULT_STALL_POLICY,
    FIRST_RUN_WINDOW_SECONDS,
    SKIP_OTHER,
    FreshnessInputs,
    FreshnessStateValue,
    ScheduledDataset,
    StallPolicy,
    SyncFreshness,
    freshness_state,
    last_alive_age_seconds,
    scheduled_datasets,
    skipping_reason,
    stalled_since,
    validate_stall_window,
)

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
WINDOW_START = NOW - timedelta(seconds=FIRST_RUN_WINDOW_SECONDS)
HOUR = 3600


def _row(**fields: object) -> SyncFreshness:
    values: dict[str, object] = {
        "provider": "p", "dataset": "d", "last_alive_at": None, "last_skipped_at": None,
        "first_run_at": None,
    }
    values.update(fields)
    return SyncFreshness(**values)  # type: ignore[arg-type]


# ── 임계 ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("interval", "threshold"),
    [(HOUR, 3 * HOUR), (3 * HOUR, 9 * HOUR), (12 * HOUR, 36 * HOUR), (24 * HOUR, 72 * HOUR),
     (5 * 60, 5400), (30 * 60, 5400), (1, 5400)],
)
def test_default_threshold_is_three_intervals_with_ninety_minute_floor(
    interval: int, threshold: int
) -> None:
    assert ScheduledDataset("p", "d", interval).stall_threshold_seconds == threshold
    assert DEFAULT_STALL_POLICY.threshold_seconds(interval) == threshold


def test_policy_variants() -> None:
    # "최대 간격 × 3 + 30분"(하한 없음)
    additive = StallPolicy(multiplier=3, slack_seconds=1800, min_seconds=0)
    assert additive.threshold_seconds(HOUR) == 3 * HOUR + 1800
    # "max(30분, 3 × 간격)"
    floor30 = StallPolicy(multiplier=3, min_seconds=1800)
    assert floor30.threshold_seconds(5 * 60) == 1800
    assert ScheduledDataset("p", "d", 7, StallPolicy(multiplier=1.5, min_seconds=0)) \
        .stall_threshold_seconds == 11  # 올림


@pytest.mark.parametrize(
    "kwargs",
    [{"multiplier": 0}, {"multiplier": -1}, {"multiplier": float("nan")}, {"min_seconds": -1},
     {"slack_seconds": -1}, {"slack_seconds": float("inf")}, {"multiplier": True},
     {"min_seconds": "90"}],
)
def test_policy_validation(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        StallPolicy(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "args",
    [("", "d", 60), ("p", "", 60), (" p", "d", 60), ("p", "d", 0), ("p", "d", -5),
     ("p", "d", 1.5), ("p", "d", True), (None, "d", 60)],
)
def test_scheduled_dataset_validation(args: tuple[object, ...]) -> None:
    with pytest.raises(ValueError):
        ScheduledDataset(*args)  # type: ignore[arg-type]


def test_from_cron() -> None:
    assert ScheduledDataset.from_cron("p", "d", "0 * * * *").interval_seconds == HOUR
    assert ScheduledDataset.from_cron("p", "d", "*/5 * * * *").interval_seconds == 300
    short = ScheduledDataset.from_cron("p", "d", "15 2,5,8,11,14,17,20,23 * * *")
    assert short.interval_seconds == 3 * HOUR and short.stall_threshold_seconds == 9 * HOUR
    regional = ScheduledDataset.from_cron("p", "d", "0 5,17 * * *")
    assert regional.interval_seconds == 12 * HOUR
    uneven = "0 6,8 * * *"
    assert ScheduledDataset.from_cron("p", "d", uneven).interval_seconds == 22 * HOUR
    assert ScheduledDataset.from_cron("p", "d", uneven, gap="min").interval_seconds == 2 * HOUR
    assert ScheduledDataset.from_cron("p", "d", '["0 5 * * *", "0 17 * * *"]') \
        .interval_seconds == 12 * HOUR
    custom = StallPolicy(min_seconds=0)
    assert ScheduledDataset.from_cron("p", "d", "*/5 * * * *", policy=custom) \
        .stall_threshold_seconds == 900
    for bad in ("not cron", "", "0 0 30 2 *"):
        with pytest.raises(ValueError):
            ScheduledDataset.from_cron("p", "d", bad)
    with pytest.raises(ValueError):
        ScheduledDataset.from_cron("p", "d", "0 * * * *", gap="avg")  # type: ignore[arg-type]


def test_scheduled_datasets_keeps_enabled_in_order() -> None:
    table = (ScheduledDataset("a", "a1", 60), ScheduledDataset("b", "b1", 60),
             ScheduledDataset("a", "a2", 60))
    assert scheduled_datasets(table, ["a"]) == (table[0], table[2])
    assert scheduled_datasets(table, []) == ()
    assert scheduled_datasets(iter(table), iter(["b", "zz"])) == (table[1],)


# ── 건너뜀·기준 시각 ─────────────────────────────────────────────────────


REASONS = frozenset({"credential_missing", "mid_targets_missing"})


def test_skipping_reason() -> None:
    skipped = NOW - timedelta(hours=1)
    assert skipping_reason(None, reasons=REASONS) is None
    assert skipping_reason(_row(), reasons=REASONS) is None
    current = _row(last_skipped_at=skipped, skip_reason="credential_missing")
    assert skipping_reason(current, reasons=REASONS) == "credential_missing"
    # 등록되지 않은 이유는 other(라벨 기수가 닫혀 있다)
    assert skipping_reason(current._replace(skip_reason="weird"), reasons=REASONS) == SKIP_OTHER
    assert skipping_reason(current._replace(skip_reason=None), reasons=REASONS) == SKIP_OTHER
    # 건너뜀 뒤 어떤 run이라도 시작했으면 건너뛰는 중이 아니다
    after = current._replace(run_after_skip_at=skipped + timedelta(seconds=1))
    assert skipping_reason(after, reasons=REASONS) is None
    same = current._replace(run_after_skip_at=skipped)
    assert skipping_reason(same, reasons=REASONS) == "credential_missing"
    # 같은 시각 이상의 살아 있는 run도
    assert skipping_reason(current._replace(last_alive_at=skipped), reasons=REASONS) is None
    older = current._replace(last_alive_at=skipped - timedelta(hours=1))
    assert skipping_reason(older, reasons=REASONS) == "credential_missing"


def test_stalled_since() -> None:
    observed = NOW - timedelta(hours=2)
    alive = NOW - timedelta(hours=5)
    kwargs = {"window_start": WINDOW_START, "observed_since": observed}
    assert stalled_since(None, **kwargs) == observed
    assert stalled_since(_row(), **kwargs) == observed
    assert stalled_since(_row(last_alive_at=alive), **kwargs) == alive
    # 살아 있는 run과 건너뜀 중 늦은 쪽
    skip = NOW - timedelta(hours=3)
    assert stalled_since(_row(last_alive_at=alive, last_skipped_at=skip), **kwargs) == skip
    # 창 밖 → 창 안 첫 run과 관측 시작 중 이른 쪽
    old = WINDOW_START - timedelta(seconds=1)
    first = NOW - timedelta(hours=30)
    assert stalled_since(_row(last_alive_at=old, first_run_at=first), **kwargs) == first
    late_first = NOW - timedelta(hours=1)
    assert stalled_since(_row(last_alive_at=old, first_run_at=late_first), **kwargs) == observed
    assert stalled_since(_row(last_alive_at=old), **kwargs) == observed
    # 창 경계는 포함
    assert stalled_since(_row(last_alive_at=WINDOW_START), **kwargs) == WINDOW_START


def test_last_alive_age() -> None:
    row = _row(last_alive_at=NOW - timedelta(minutes=10))
    age = last_alive_age_seconds(row, now=NOW, window_start=WINDOW_START, observed_since=NOW)
    assert age == 600
    future = _row(last_alive_at=NOW + timedelta(minutes=10))
    assert last_alive_age_seconds(
        future, now=NOW, window_start=WINDOW_START, observed_since=NOW
    ) == 0.0


def test_naive_datetimes_are_rejected() -> None:
    naive = datetime(2026, 12, 3, 12, 0)
    with pytest.raises(ValueError):
        stalled_since(None, window_start=naive, observed_since=NOW)
    with pytest.raises(ValueError):
        stalled_since(_row(last_alive_at=naive), window_start=WINDOW_START, observed_since=NOW)
    with pytest.raises(ValueError):
        skipping_reason(_row(last_skipped_at=naive), reasons=REASONS)
    with pytest.raises(ValueError):
        freshness_state(FreshnessInputs(last_success_at=None), now=naive)
    # 다른 시각대끼리는 비교된다
    kst = timezone(timedelta(hours=9))
    assert stalled_since(
        _row(last_alive_at=NOW.astimezone(kst)), window_start=WINDOW_START, observed_since=NOW
    ) == NOW


# ── 신선도 상태 ─────────────────────────────────────────────────────────


def _state(age: float | None, **kwargs: object) -> str:
    flags = {key: kwargs.pop(key) for key in list(kwargs) if key in {
        "failed", "partial", "skipped", "enabled", "ever_attempted", "next_due_at",
        "consecutive_failures"}}
    success = None if age is None else NOW - timedelta(seconds=age)
    return freshness_state(
        FreshnessInputs(last_success_at=success, **flags),  # type: ignore[arg-type]
        now=NOW, **kwargs,  # type: ignore[arg-type]
    )


def test_state_values_match_the_ops_contract() -> None:
    pydantic_models = pytest.importorskip("kortravelcommon.ops.models")
    assert set(typing.get_args(FreshnessStateValue)) == set(
        typing.get_args(pydantic_models.FreshnessState)
    )


@pytest.mark.parametrize(
    ("age", "flags", "expected"),
    [
        (100, {}, "fresh"),
        (HOUR, {}, "due"),
        (3 * HOUR, {}, "stale"),
        (100, {"partial": True}, "due"),
        (100, {"failed": True}, "due"),
        (3 * HOUR, {"failed": True}, "failing"),
        (None, {"failed": True}, "failing"),
        (None, {}, "unknown"),
        (None, {"ever_attempted": True}, "unknown"),
        (None, {"ever_attempted": False}, "never_run"),
        (None, {"ever_attempted": False, "skipped": True}, "unknown"),
        (100, {"ever_attempted": False}, "fresh"),  # 성공이 있으면 never_run이 아니다
        (100, {"skipped": True}, "unknown"),
        (3 * HOUR, {"skipped": True}, "stale"),
        (3 * HOUR, {"skipped": True, "failed": True}, "stale"),
        (100, {"enabled": False, "failed": True}, "disabled"),
        (None, {"enabled": False, "ever_attempted": False}, "disabled"),
        (100, {"next_due_at": NOW - timedelta(seconds=1)}, "due"),
        (100, {"next_due_at": NOW}, "due"),  # 경계는 "이상"
        (100, {"next_due_at": NOW + timedelta(seconds=1)}, "fresh"),
    ],
)
def test_freshness_state_table(age: float | None, flags: dict[str, object], expected: str) -> None:
    assert _state(age, interval_seconds=HOUR, sla_seconds=3 * HOUR, **flags) == expected


def test_without_sla_or_interval() -> None:
    assert _state(10 * 24 * HOUR) == "fresh"  # 정책이 없으면 나이만으로 낡지 않는다
    assert _state(100, failed=True) == "failing"  # SLA가 없으면 실패는 곧 failing
    assert _state(None) == "unknown"
    assert _state(100, skipped=True) == "unknown"


def test_failing_after_failures() -> None:
    kwargs = {"interval_seconds": HOUR, "sla_seconds": 3 * HOUR}
    assert _state(100, failed=True, consecutive_failures=1, failing_after_failures=2,
                  **kwargs) == "due"
    assert _state(100, failed=True, consecutive_failures=2, failing_after_failures=2,
                  **kwargs) == "failing"
    # failed인데 0이면 1로 본다
    assert _state(100, failed=True, failing_after_failures=1, **kwargs) == "failing"
    # failed가 아니면 연속 실패 수는 보지 않는다
    assert _state(100, consecutive_failures=5, failing_after_failures=1, **kwargs) == "fresh"
    for bad in (0, -1, True, 1.5):
        with pytest.raises(ValueError):
            _state(100, failing_after_failures=bad, **kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [{"interval_seconds": 0}, {"sla_seconds": -1}, {"interval_seconds": float("nan")},
     {"sla_seconds": True}],
)
def test_freshness_parameter_validation(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        _state(100, **kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [{"consecutive_failures": -1}, {"consecutive_failures": 1.0}, {"failed": 1},
     {"ever_attempted": "yes"}, {"enabled": None}],
)
def test_inputs_validation(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        FreshnessInputs(last_success_at=None, **kwargs)  # type: ignore[arg-type]


# ── 다른 앱의 판정을 같은 함수로(채택 꼴, docs §채택) ───────────────────


def test_transport_style_failing_on_last_error_and_next_due() -> None:
    """transport: 오류 열이 있으면 failing, 성공 없으면 unknown, 예정 시각이 지나면 due."""

    def transport(last_error: bool, success_age: float | None, due_in: float | None) -> str:
        due_at = None if due_in is None else NOW + timedelta(seconds=due_in)
        return _state(success_age, failed=last_error, next_due_at=due_at,
                      failing_after_failures=1)

    assert transport(True, 10, 100) == "failing"
    assert transport(True, None, None) == "failing"
    assert transport(False, None, None) == "unknown"
    assert transport(False, 10, -1) == "due"
    assert transport(False, 10, 100) == "fresh"


def test_geo_style_backup_freshness() -> None:
    """geo 백업: 성공 없이 실패 → failing, 연속 실패 2 → failing, 간격 2배 → stale."""
    interval = 24 * HOUR

    def geo(failures: int, success_age: float | None) -> str:
        return _state(success_age, failed=failures > 0, consecutive_failures=failures,
                      failing_after_failures=2, interval_seconds=interval,
                      sla_seconds=2 * interval)

    assert geo(1, None) == "failing"
    assert geo(2, HOUR) == "failing"
    assert geo(1, HOUR) == "due"
    assert geo(0, 3 * interval) == "stale"
    assert geo(0, interval + 1) == "due"
    assert geo(0, HOUR) == "fresh"


def test_map_style_policy_sla() -> None:
    """map: 정책 stale_after만 있다 — `stale`이 Map의 `overdue`다."""
    assert _state(None, ever_attempted=False, sla_seconds=HOUR) == "never_run"
    assert _state(HOUR, sla_seconds=HOUR) == "stale"
    assert _state(HOUR - 1, sla_seconds=HOUR) == "fresh"
    assert _state(10, enabled=False, sla_seconds=HOUR) == "disabled"


# ── 속성(property) 시험 ─────────────────────────────────────────────────

_STATES = set(typing.get_args(FreshnessStateValue))
#: 같은 근거에서 나이가 늘 때 상태는 이 순서로만 움직인다(`unknown`은 건너뛰는 중의 SLA 전).
_RANK = {"fresh": 0, "unknown": 0, "due": 1, "stale": 2, "failing": 2}


def _random_inputs(rng: random.Random) -> dict[str, object]:
    return {
        "failed": rng.random() < 0.3,
        "partial": rng.random() < 0.2,
        "skipped": rng.random() < 0.2,
        "enabled": rng.random() < 0.9,
        "ever_attempted": rng.choice([None, True, False]),
        "consecutive_failures": rng.randint(0, 4),
        "next_due_at": rng.choice([None, NOW + timedelta(seconds=rng.randint(-7200, 7200))]),
    }


@pytest.mark.parametrize("seed", range(6))
def test_property_state_in_vocabulary_and_monotone_in_age(seed: int) -> None:
    rng = random.Random(seed)
    for _ in range(300):
        flags = _random_inputs(rng)
        interval = rng.choice([None, 60, HOUR, 12 * HOUR])
        sla = rng.choice([None, 2 * HOUR, 3 * HOUR, 36 * HOUR])
        failing_after = rng.choice([None, 1, 2, 3])
        has_success = rng.random() < 0.85
        previous: str | None = None
        for age in sorted(rng.uniform(0, 48 * HOUR) for _ in range(12)):
            state = _state(age if has_success else None, interval_seconds=interval,
                           sla_seconds=sla, failing_after_failures=failing_after, **flags)
            assert state in _STATES
            if previous is not None:
                if previous in {"disabled", "never_run"} or state in {"disabled", "never_run"}:
                    assert state == previous  # 나이와 무관한 상태
                else:
                    # 같은 근거에서 나이가 늘면 상태가 좋아지지 않고, 한 번 낡으면 그대로다
                    assert _RANK[state] >= _RANK[previous]
                    if previous in {"stale", "failing"}:
                        assert state == previous
            previous = state


@pytest.mark.parametrize("seed", range(4))
def test_property_stall_age_never_negative_and_since_bounded(seed: int) -> None:
    rng = random.Random(100 + seed)

    def moment() -> datetime | None:
        return rng.choice([None, NOW - timedelta(seconds=rng.randint(-3600, 10 * 24 * HOUR))])

    for _ in range(1000):
        row = _row(last_alive_at=moment(), last_skipped_at=moment(), first_run_at=moment(),
                   skip_reason=rng.choice([None, "credential_missing", "x"]),
                   run_after_skip_at=moment())
        observed = NOW - timedelta(seconds=rng.randint(0, 3 * 24 * HOUR))
        since = stalled_since(row, window_start=WINDOW_START, observed_since=observed)
        alive = [m for m in (row.last_alive_at, row.last_skipped_at) if m is not None]
        if alive and max(alive) >= WINDOW_START:
            assert since == max(alive)
        elif row.first_run_at is not None:
            assert since == min(row.first_run_at, observed)
        else:
            assert since == observed
        assert last_alive_age_seconds(
            row, now=NOW, window_start=WINDOW_START, observed_since=observed
        ) >= 0
        reason = skipping_reason(row, reasons=REASONS)
        assert reason is None or reason in REASONS | {SKIP_OTHER}


# ── 리뷰 회귀 ───────────────────────────────────────────────────────────


def test_validate_stall_window() -> None:
    with pytest.raises(ValueError, match="weekly"):
        ScheduledDataset.from_cron("p", "weekly", "0 3 * * 1")  # 기본 창(7일)보다 긴 임계
    weekly = ScheduledDataset.from_cron("p", "weekly", "0 3 * * 1", window_seconds=None)
    monthly = ScheduledDataset.from_cron("p", "monthly", "0 3 1 * *",
                                         window_seconds=120 * 24 * HOUR)
    hourly = ScheduledDataset.from_cron("p", "hourly", "0 * * * *")
    validate_stall_window([hourly])
    with pytest.raises(ValueError, match="weekly"):
        validate_stall_window([hourly, weekly])
    validate_stall_window([weekly], window_seconds=30 * 24 * HOUR)
    with pytest.raises(ValueError, match="monthly"):
        validate_stall_window([weekly, monthly], window_seconds=30 * 24 * HOUR)
    with pytest.raises(ValueError):
        validate_stall_window([hourly], window_seconds=0)
    with pytest.raises(ValueError):
        validate_stall_window(["x"])  # type: ignore[list-item]


def test_strict_collection_arguments() -> None:
    row = _row(last_skipped_at=NOW, skip_reason="a")
    with pytest.raises(ValueError):
        skipping_reason(row, reasons="abc")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        scheduled_datasets([ScheduledDataset("a", "d", 60)], "a")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        ScheduledDataset("p", "d", 60, None)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        ScheduledDataset("p", "d", 10**400)
    with pytest.raises(ValueError):
        StallPolicy(multiplier=1e300).threshold_seconds(1e10)
    with pytest.raises(ValueError):
        FreshnessInputs(last_success_at=datetime(2026, 1, 1))
    with pytest.raises(ValueError):
        FreshnessInputs(last_success_at=None, next_due_at=datetime(2026, 1, 1))
