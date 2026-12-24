# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""회수 범위·평가 이력·실행 진단의 운영 경계."""

from dataclasses import replace

import pytest

from kortravelcommon.dagster_diagnostics import (
    ACTIVE_RUN_STATUSES,
    RecoveryObservation,
    has_tick_failure_streak,
    run_phase,
    step_status,
)


def test_zero_recovered_does_not_mean_checked_or_clear():
    before = RecoveryObservation(scan_started=False, scan_complete=False, recovered_count=0)
    partial = replace(before, scan_started=True)
    empty = replace(partial, scan_complete=True)
    assert [s.scan_state for s in (before, partial, empty)] == ["unchecked", "partial", "complete"]
    for scan in (before, partial, empty):
        assert scan.remaining_state == "unknown"
        limited = replace(scan, remaining_count=0)
        assert limited.remaining_state == "unknown"
        full = replace(limited, remaining_complete=True)
        assert full.remaining_state == ("clear" if scan is empty else "unknown")


def test_remaining_evidence_survives_starvation_but_not_a_failed_lookup():
    # 앞 단계의 lease 회수와 이번 소유 실행 순회는 독립이다.
    scan = RecoveryObservation(scan_started=False, scan_complete=False, recovered_count=2)
    stuck = replace(scan, remaining_count=2, oldest_age_seconds=0)
    assert stuck.scan_state == "unchecked"
    assert stuck.remaining_state == "present"
    assert replace(stuck, scan_started=True).remaining_state == "present"
    failed = replace(scan, lookup_failed=True)
    assert failed.remaining_state == "unknown"
    assert failed.remaining_count is None and failed.oldest_age_seconds is None
    with pytest.raises(ValueError):
        replace(stuck, lookup_failed=True)


@pytest.mark.parametrize(
    "fields",
    [
        {"scan_complete": True},
        {"scan_started": 1},
        {"lookup_failed": "false"},
        {"recovered_count": -1},
        {"recovered_count": True},
        {"remaining_count": 0.0},
        {"remaining_count": -1},
        {"remaining_complete": True},
        {"remaining_count": 0, "oldest_age_seconds": 1},
        {"remaining_count": 1, "oldest_age_seconds": float("nan")},
        {"remaining_count": 1, "oldest_age_seconds": float("inf")},
        {"remaining_count": 1, "oldest_age_seconds": -1},
        {"remaining_count": 1, "oldest_age_seconds": False},
    ],
)
def test_inconsistent_scan_is_not_a_healthy_zero(fields):
    with pytest.raises(ValueError):
        replace(
            RecoveryObservation(scan_started=False, scan_complete=False, recovered_count=0),
            **fields,
        )


def test_tick_window_only_uses_the_requested_latest_history():
    def latest_first():
        yield from ("FAILURE",) * 3
        pytest.fail("관측 범위보다 오래된 평가는 읽지 않는다")

    assert has_tick_failure_streak(latest_first(), count=3) is True
    assert has_tick_failure_streak(["FAILURE"] * 3 + ["SUCCESS"], count=3) is True
    assert has_tick_failure_streak([], count=3) is None
    assert has_tick_failure_streak(["FAILURE"], count=3) is None
    assert has_tick_failure_streak(["FAILURE"] * 2, count=3) is None
    assert has_tick_failure_streak(["FAILURE", "unknown", "FAILURE"], count=3) is None


@pytest.mark.parametrize("middle", ["SKIPPED", "STARTED", "SUCCESS"])
def test_tick_streak_cannot_jump_over_an_evaluation(middle):
    assert has_tick_failure_streak(["FAILURE", middle, "FAILURE"], count=3) is False


@pytest.mark.parametrize("count", [0, -1, True, 1.0])
def test_empty_window_never_alerts(count):
    with pytest.raises(ValueError):
        has_tick_failure_streak([], count=count)


def test_run_phase_matches_ops_without_interpreting_unknown_as_finished():
    from typing import get_args

    pytest.importorskip("pydantic")
    from kortravelcommon.ops.dagster_bridge import TERMINAL_STATUSES
    from kortravelcommon.ops.models import RunStatus

    for status in get_args(RunStatus):
        expected = "terminal" if status in TERMINAL_STATUSES else "active"
        assert run_phase(status) == expected
    assert run_phase("CANCELING") == "active"
    assert run_phase("SUSPENDED") == "active"
    assert "SUSPENDED" not in ACTIVE_RUN_STATUSES  # 앱이 조회 조건에 그대로 넣는다.
    assert run_phase("CANCELED") == "terminal"
    for raw in ("MANAGED", "STARTED ", "FAILURE_MESSAGE", None, {}):
        assert run_phase(raw) == "unknown"


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("SUCCESS", "SUCCEEDED"),
        ("FAILURE", "FAILED"),
        ("SKIPPED", "SKIPPED"),
        ("IN_PROGRESS", "RUNNING"),
        (None, "PENDING"),
        ("RETRYING", None),
        ("STEP_START", None),
        ("", None),
        ([], None),
    ],
)
def test_graphql_step_summary_is_not_an_event_or_retry_policy(status, expected):
    assert step_status(status) == expected
