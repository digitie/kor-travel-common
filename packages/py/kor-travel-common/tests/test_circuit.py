# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""회로 차단기: 연속 실패로 열림, half-open 시험 하나, 세대가 다른 늦은 결과 무시."""

from __future__ import annotations

import pytest

from kortravelcommon.circuit import CircuitToken, TransportCircuit


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_opens_after_threshold_and_allows_single_trial() -> None:
    clock = Clock()
    circuit = TransportCircuit(clock=clock, open_seconds=10, failure_threshold=2)
    first = circuit.acquire()
    assert first == CircuitToken(False, 0)
    assert circuit.failure(first) is False
    assert circuit.failure(circuit.acquire()) is True
    assert circuit.is_open and circuit.acquire() is None
    assert circuit.remaining_open_seconds() == 10
    clock.now = 10
    trial = circuit.acquire()
    assert trial is not None and trial.trial
    assert circuit.acquire() is None  # 시험은 하나만
    circuit.success(trial)
    assert not circuit.is_open and circuit.remaining_open_seconds() == 0


def test_failed_trial_reopens_and_release_frees_trial_slot() -> None:
    clock = Clock()
    circuit = TransportCircuit(clock=clock, open_seconds=5, failure_threshold=1)
    assert circuit.failure(circuit.acquire()) is True
    clock.now = 5
    trial = circuit.acquire()
    circuit.release(trial)  # 취소 — 다음 시험을 허락
    trial = circuit.acquire()
    assert trial is not None and trial.trial
    assert circuit.failure(trial) is True
    assert circuit.acquire() is None and circuit.remaining_open_seconds() == 5


def test_stale_generation_results_are_ignored() -> None:
    clock = Clock()
    circuit = TransportCircuit(clock=clock, open_seconds=5, failure_threshold=1)
    slow = circuit.acquire()
    assert circuit.failure(circuit.acquire()) is True  # 다른 호출이 회로를 연다
    circuit.success(slow)  # 열리기 전에 출발한 느린 성공은 회로를 닫지 않는다
    assert circuit.is_open
    clock.now = 5
    trial = circuit.acquire()
    circuit.success(trial)
    assert circuit.failure(slow) is False  # 옛 실패가 닫힌 회로의 연속 실패를 올리지 않는다
    assert circuit.failure(circuit.acquire()) is True


@pytest.mark.parametrize(
    "kwargs",
    [{"open_seconds": 0}, {"open_seconds": float("inf")}, {"open_seconds": True},
     {"failure_threshold": 0}, {"failure_threshold": 1.5}],
)
def test_rejects_invalid_settings(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        TransportCircuit(**kwargs)


def test_abandoned_trial_is_leased_not_permanent() -> None:
    clock = Clock()
    circuit = TransportCircuit(clock=clock, open_seconds=5, failure_threshold=1)
    circuit.failure(circuit.acquire())
    clock.now = 5
    assert circuit.acquire() is not None  # 시험 token을 받고 결과 없이 버린다
    clock.now = 9
    assert circuit.acquire() is None
    clock.now = 10
    retry = circuit.acquire()
    assert retry is not None and retry.trial
    circuit.success(retry)
    assert not circuit.is_open
