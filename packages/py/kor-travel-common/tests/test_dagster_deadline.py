# SPDX-License-Identifier: GPL-3.0-or-later AND MIT
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# SPDX-FileCopyrightText: 2026 kor-travel-concierge contributors
# Origin: kor-travel-map@9911f3a6 packages/kor-travel-map-dagster/tests/test_mois_chunked_load.py
# Derived-From: kor-travel-transport@25415235 backend/tests/test_collector_recovery.py
# Derived-From: kor-travel-weather@49547bc3
#   packages/kor-travel-weather-dagster/tests/test_retention_status.py
# Derived-From: kor-travel-concierge@857a7704 backend/tests/test_dagster_recovery.py
# Derived-From: _run_clock_start, reconcile_collection_runs,
#   export_attempt_prune_budget, native_runtime_expired
# Modified: 2026-12-14 — 실행 시간과 소유권 확인의 경계 조건을 독립적으로 검증한다.
"""실행 상한과 메타데이터 판정 회귀 시험."""

import asyncio
from types import SimpleNamespace

import pytest

from kortravelcommon.dagster_deadline import (
    RunMetadataState,
    probe_run,
    remaining_run_seconds,
    run_start_or_now,
)


@pytest.mark.parametrize("start", [None, True, "3", 0, -1, 101, float("inf"), float("nan")])
def test_invalid_start_counts_from_now(start: object) -> None:
    assert run_start_or_now(start, now=100.0) == 100.0


def test_elapsed_includes_previous_steps_and_keeps_overruns() -> None:
    start = run_start_or_now(10.25, now=100.5)
    assert start == 10.25
    assert remaining_run_seconds(90, elapsed_seconds=100.5 - start) == -0.25
    assert remaining_run_seconds(90, elapsed_seconds=90) == 0


@pytest.mark.parametrize(("elapsed", "expected"), [(0, 60), (50.25, 19.75), (70, 0), (100, 0)])
def test_step_budget_reserves_tail_and_caps_work(elapsed: float, expected: float) -> None:
    assert (
        remaining_run_seconds(100, elapsed_seconds=elapsed, reserve_seconds=30, cap_seconds=60)
        == expected
    )


@pytest.mark.parametrize(
    ("run", "state", "terminal"),
    [
        (None, RunMetadataState.MISSING, None),
        (SimpleNamespace(is_finished=False), RunMetadataState.ACTIVE, False),
        (SimpleNamespace(is_finished=True), RunMetadataState.TERMINAL, True),
    ],
)
def test_owner_lookup(run, state, terminal) -> None:
    result = probe_run(lambda: run)
    assert result.state is state
    assert result.terminal_or_none() is terminal


@pytest.mark.parametrize("timeout", [None, 5.0])
def test_lookup_failure_never_becomes_missing(timeout: float | None) -> None:
    error = TimeoutError("private metadata")

    def unavailable():
        raise error

    result = probe_run(unavailable, timeout_seconds=timeout)
    assert result.state is RunMetadataState.UNAVAILABLE
    assert "private metadata" not in repr(result)
    with pytest.raises(TimeoutError) as caught:
        result.terminal_or_none()
    assert caught.value is error


@pytest.mark.parametrize("timeout", [None, 5.0])
def test_cancellation_is_not_a_metadata_outage(timeout: float | None) -> None:
    def cancelled():
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        probe_run(cancelled, timeout_seconds=timeout)


def test_invalid_terminal_flag_never_authorizes_recovery() -> None:
    result = probe_run(lambda: SimpleNamespace(is_finished="false"))
    assert result.state is RunMetadataState.UNAVAILABLE
    with pytest.raises(TypeError):
        result.terminal_or_none()
