# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: pinvi@d64c3fe apps/api/app/clients/_resilience.py
# Derived-From: TransportCircuit
# Modified: 2026-12-17 — 열림 임계(`failure_threshold`)를 인자로, token을 이름 있는 tuple로 바꾸고
#   Prometheus counter(앱 지표)는 옮기지 않았다.
"""의존 서비스 하나의 회로 차단기(표준 라이브러리만).

연속 실패가 `failure_threshold`번이면 회로를 연다. 열린 동안(`open_seconds`)은 호출하지 않고
바로 거부한다(`acquire()`가 `None`). 시간이 지나면 **시험 호출 하나만** 허락한다(half-open).
시험 token이 결과 없이 버려지면 `open_seconds` 뒤 다음 시험을 허락한다(영원히 열려 있지 않게).
시험이 성공하면 닫고, 실패하면 다시 연다.

세대(generation): 회로가 열리거나 닫힐 때마다 세대가 바뀐다. 바뀌기 전에 출발한 호출의 결과는
무시한다 — 느린 옛 호출 하나의 성공이 방금 연 회로를 닫거나, 옛 실패가 방금 닫힌 회로의 연속
실패 수를 올리지 않게 한다.

사용::

    permit = circuit.acquire()
    if permit is None:
        raise Unavailable(retry_after=circuit.remaining_open_seconds())
    try:
        response = await send()
    except TransportError:
        if circuit.failure(permit):
            log.warning("회로 열림")
        raise
    except BaseException:
        circuit.release(permit)  # 취소 등 판정할 수 없는 종료 — 시험 자리만 돌려준다
        raise
    circuit.success(permit)

무엇을 실패로 셀지(연결 오류·5xx만인지 등)는 호출자가 정한다. 상태는 객체 하나에 있고 잠금이
없다 — asyncio worker 하나가 소유하는 용도다. 스레드 사이에 나눠 쓰려면 호출자가 잠근다.
여러 프로세스는 각자 회로를 가진다(서로의 관측을 나누지 않는다).
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from typing import NamedTuple

__all__ = ["CircuitToken", "TransportCircuit"]


class CircuitToken(NamedTuple):
    """`acquire()`가 준 호출 허가. `trial`이면 half-open 시험 호출이다."""

    trial: bool
    generation: int


class TransportCircuit:
    """연속 실패로 열리고, half-open 시험 하나로 닫히는 회로."""

    def __init__(
        self,
        *,
        clock: Callable[[], float] = time.monotonic,
        open_seconds: float = 120.0,
        failure_threshold: int = 3,
    ) -> None:
        if (
            isinstance(open_seconds, bool)
            or not isinstance(open_seconds, (int, float))
            or not math.isfinite(open_seconds)
            or open_seconds <= 0
        ):
            raise ValueError("open_seconds는 유한한 양수여야 합니다.")
        if type(failure_threshold) is not int or failure_threshold < 1:
            raise ValueError("failure_threshold는 1 이상의 정수여야 합니다.")
        self._clock = clock
        self._open_seconds = float(open_seconds)
        self._threshold = failure_threshold
        self._failures = 0
        self._opened_at: float | None = None
        self._trial = False
        self._trial_at = 0.0
        self._generation = 0

    @property
    def is_open(self) -> bool:
        """열려 있으면(시험 대기·시험 중 포함) True."""
        return self._opened_at is not None

    def acquire(self) -> CircuitToken | None:
        """호출해도 되면 permit, 거부해야 하면 None."""
        if self._opened_at is None:
            return CircuitToken(False, self._generation)
        now = self._clock()
        if now - self._opened_at < self._open_seconds:
            return None
        # 시험 token이 결과 없이 버려져도(release 누락) open_seconds 뒤에는 새 시험을 허락한다.
        if self._trial and now - self._trial_at < self._open_seconds:
            return None
        self._trial = True
        self._trial_at = now
        return CircuitToken(True, self._generation)

    def success(self, permit: CircuitToken) -> None:
        if permit.generation != self._generation:
            return
        if self._opened_at is not None:
            self._generation += 1
        self._failures = 0
        self._opened_at = None
        self._trial = False

    def failure(self, permit: CircuitToken) -> bool:
        """실패를 센다. 이 실패로 회로가 열렸으면 True(경고를 한 번만 남기도록)."""
        if permit.generation != self._generation:
            return False
        self._failures += 1
        if permit.trial or self._failures >= self._threshold:
            self._opened_at = self._clock()
            self._generation += 1
            self._trial = False
            return True
        return False

    def release(self, permit: CircuitToken) -> None:
        """성공도 실패도 아닌 종료(취소 등). 시험 호출이었으면 다음 시험을 허락한다."""
        if permit.trial and permit.generation == self._generation:
            self._trial = False

    def remaining_open_seconds(self) -> float:
        """열린 회로가 시험 호출을 받기까지 남은 초. 닫혀 있으면 0."""
        if self._opened_at is None:
            return 0.0
        return max(0.0, self._open_seconds - (self._clock() - self._opened_at))
