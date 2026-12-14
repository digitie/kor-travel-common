# SPDX-License-Identifier: GPL-3.0-or-later AND MIT
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# SPDX-FileCopyrightText: 2026 kor-travel-concierge contributors
# Origin: kor-travel-transport@25415235 backend/app/dagster/recovery.py
# Derived-From: kor-travel-map@9911f3a6
#   packages/kor-travel-map-dagster/src/kortravelmap/dagster/upstream_signal.py
# Derived-From: kor-travel-map@9911f3a6
#   packages/kor-travel-map-dagster/src/kortravelmap/dagster/mois_chunked_load.py
# Derived-From: kor-travel-transport@25415235 backend/app/dagster/address_refresh.py
# Derived-From: kor-travel-weather@49547bc3
#   packages/kor-travel-weather-dagster/src/kortravelweather_dagster/retention.py
# Derived-From: kor-travel-weather@49547bc3
#   packages/kor-travel-weather-dagster/src/kortravelweather_dagster/sync_recovery.py
# Derived-From: kor-travel-concierge@857a7704 backend/ktc/dagster/runtime.py
# Derived-From: run_deadline, _run_clock_start, _prepare_budget, reconcile_collection_runs,
#   export_attempt_prune_budget, terminal_worker, native_runtime_expired, reconcile_one
# Modified: 2026-12-14 — 실행 시간 계산과 메타데이터 판정을 분리하고 회수 정책은 호출자에 둔다.
"""Dagster 실행 예산과 소유자 상태 판정. 저장소 조회와 취소 처리는 앱이 맡는다."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Protocol

from .deadline import call_with_deadline


def run_start_or_now(start_time: object, *, now: float) -> float:
    """유효한 실행 시작 시각이 없으면 호출 시점부터 예산을 재는 작업에만 쓴다."""
    if isinstance(start_time, bool) or not isinstance(start_time, int | float):
        return now
    if not 0 < start_time <= now or not math.isfinite(start_time):
        return now
    return float(start_time)


def remaining_run_seconds(
    max_runtime_seconds: float,
    *,
    elapsed_seconds: float,
    reserve_seconds: float = 0,
    cap_seconds: float | None = None,
) -> float:
    """실행의 남은 초를 계산한다. 단계 상한이 있을 때만 0과 상한 사이로 제한한다."""
    remaining = max_runtime_seconds - elapsed_seconds - reserve_seconds
    if cap_seconds is None:
        return remaining
    return max(0.0, min(cap_seconds, remaining))


class _Run(Protocol):
    @property
    def is_finished(self) -> bool: ...


class RunMetadataState(Enum):
    """소유자 조회 결과. 누락과 조회 장애는 서로 다른 복구 조건이다."""

    ACTIVE = auto()
    TERMINAL = auto()
    MISSING = auto()
    UNAVAILABLE = auto()


def classify_run(run: _Run | None) -> RunMetadataState:
    """조회가 성공한 경우에만 사용한다. 취소 진행 중인 실행은 아직 종료되지 않았다."""
    if run is None:
        return RunMetadataState.MISSING
    finished = run.is_finished
    if not isinstance(finished, bool):
        raise TypeError("Dagster 실행 종료 여부는 bool이어야 합니다.")
    return RunMetadataState.TERMINAL if finished else RunMetadataState.ACTIVE


@dataclass(frozen=True, slots=True)
class RunProbe:
    """조회 오류 원본은 예외 전달에만 사용하고 상태 표현에는 포함하지 않는다."""

    state: RunMetadataState
    error: Exception | None = field(default=None, repr=False)

    def terminal_or_none(self) -> bool | None:
        """누락만 None으로 전달하고 조회 장애는 원래 예외로 전파한다."""
        if self.error is not None:
            raise self.error
        if self.state is RunMetadataState.MISSING:
            return None
        return self.state is RunMetadataState.TERMINAL


def probe_run(
    lookup: Callable[[], _Run | None], *, timeout_seconds: float | None = None
) -> RunProbe:
    """소유자를 한 번만 조회한다. Dagster 중단과 비동기 취소 신호는 그대로 전달한다."""
    try:
        if timeout_seconds is None:
            run = lookup()
        else:
            run = call_with_deadline(lookup, timeout_seconds=timeout_seconds)
        return RunProbe(classify_run(run))
    except Exception as exc:
        return RunProbe(RunMetadataState.UNAVAILABLE, exc)
