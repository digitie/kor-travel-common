# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-weather@3f02ae459016251f844e708d341c2438999d8ae7 src/kortravelweather/sync_freshness.py
# Derived-From: ScheduledDataset, SyncFreshness, SyncStateSnapshot, skipping_reason, stalled_since,
#   scheduled_datasets; packages/kor-travel-weather-api/src/kortravelweather_api/ops_query.py
#   의 데이터셋 상태 판정(`fresh`·`due`·`stale`·`failing`·`unknown`)
# Modified: 2026-12-18 — Weather 정규 schedule 표·건너뜀 이유를 걷어내고 앱이 주입하게 했다.
#   임계 배수·하한을 `StallPolicy`로, 건너뜀 이유 목록을 인자로, 운영 콘솔 상태 판정을
#   `freshness_state`(공용 `FreshnessState` 일곱 값)로 일반화했다.
"""수집 정지(collection stalled)·신선도 판정 — 표준 라이브러리만, DB·Dagster·pydantic 없음.

두 질문에 답한다.

1. **수집이 멈췄나**(Prometheus 경보용). 정규 schedule로 도는 수집 단위(`ScheduledDataset`,
   앱이 고르는 `(provider, dataset)` 쌍)마다 마지막으로 **살아 있던 때**(성공·부분 성공 run의
   시작, 또는 의도된 건너뜀) 뒤 지난 초(`last_alive_age_seconds`)를 계산해 임계
   (`ScheduledDataset.stall_threshold_seconds` = 정규 tick 최대 간격 × 배수, 하한)와 비교한다.
   끝난 run이 실패해야 울리는 실패 상태 경보는 run이 아예 생기지 않는 정지(schedule·daemon 멈춤)를
   보지 못한다 — 이것이 그 빈칸을 덮는다.
2. **운영 콘솔 신선도 상태**(`freshness_state`). 공용 `ops.models.FreshnessState`의 일곱 값
   (`fresh`·`due`·`stale`·`failing`·`unknown`·`never_run`·`disabled`) 중 하나를 고른다.

시각은 timezone이 있는 `datetime`이다(naive는 ValueError). 표(어느 수집이 얼마 간격으로 도는가)와
건너뜀 이유 목록은 앱 데이터라 앱이 가진다. 정본 설명은
`docs/architecture/failure-cause-labels.md` §수집 정지·신선도다.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal, NamedTuple

from .cron_period import cron_period

__all__ = [
    "DEFAULT_STALL_POLICY",
    "FIRST_RUN_WINDOW_SECONDS",
    "SKIP_OTHER",
    "FreshnessInputs",
    "FreshnessStateValue",
    "ScheduledDataset",
    "StallPolicy",
    "SyncFreshness",
    "SyncStateSnapshot",
    "freshness_state",
    "last_alive_age_seconds",
    "scheduled_datasets",
    "skipping_reason",
    "stalled_since",
    "validate_stall_window",
]

#: 공용 `kortravelcommon.ops.models.FreshnessState`와 같은 값(pydantic 없이 쓰려고 따로 적고,
#: 시험이 둘이 같은지 고정한다).
FreshnessStateValue = Literal[
    "fresh", "due", "stale", "failing", "unknown", "never_run", "disabled"
]

#: 살아 있던 때로 믿는 기본 창(초, 7일). 가장 큰 임계보다 길어야 한다(`StallPolicy` 설명).
FIRST_RUN_WINDOW_SECONDS: Final = 7 * 24 * 3600
#: 등록되지 않은 건너뜀 이유를 metric label로 낼 때 쓰는 값.
SKIP_OTHER: Final = "other"
#: 간격 상한(1년). 그보다 성긴 수집은 정지 판정 대상이 아니다.
_MAX_INTERVAL_SECONDS: Final = 366 * 24 * 3600


def _aware(value: datetime, name: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name}은 timezone이 있는 datetime이어야 합니다.")
    return value


def _optional_aware(value: datetime | None, name: str) -> datetime | None:
    return None if value is None else _aware(value, name)


def _non_negative_seconds(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name}은 초 단위 숫자여야 합니다.")
    seconds = float(value)
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError(f"{name}은 0 이상의 유한한 초여야 합니다.")
    return seconds


def _positive_seconds(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name}은 초 단위 숫자여야 합니다.")
    seconds = float(value)
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"{name}은 0보다 큰 유한한 초여야 합니다.")
    return seconds


@dataclass(frozen=True, slots=True)
class StallPolicy:
    """정지 임계 = max(간격 × `multiplier` + `slack_seconds`, `min_seconds`), 올림 정수 초.

    기본값(× 3, 여유 0, 최소 90분)은 정규 tick 둘을 연달아 놓쳐도(배포 중 schedule pause, 일시
    장애) 울리지 않고, 셋째도 살아 있지 못하면 울린다. 하한 90분은 daemon CPU 포화로 5분 주기
    tick이 35~90분 비던 Weather 운영 관측에서 왔다. 보충 tick(catch-up)은 간격에 넣지 않는다.
    다른 꼴의 임계도 같은 식으로 적는다 — 예: "최대 간격 × 3 + 30분"은
    `StallPolicy(multiplier=3, slack_seconds=1800, min_seconds=0)`.
    """

    multiplier: float = 3
    min_seconds: float = 90 * 60
    slack_seconds: float = 0

    def __post_init__(self) -> None:
        _positive_seconds(self.multiplier, "multiplier")
        _non_negative_seconds(self.min_seconds, "min_seconds")
        _non_negative_seconds(self.slack_seconds, "slack_seconds")

    def threshold_seconds(self, interval_seconds: float) -> int:
        interval = _positive_seconds(interval_seconds, "interval_seconds")
        value = max(self.multiplier * interval + self.slack_seconds, self.min_seconds)
        if not math.isfinite(value):
            raise ValueError("임계가 유한한 초가 아닙니다(간격·배수가 너무 큽니다).")
        return math.ceil(value)


DEFAULT_STALL_POLICY: Final = StallPolicy()


@dataclass(frozen=True, slots=True)
class ScheduledDataset:
    """정규 schedule이 run을 남기는 수집 단위 하나.

    `provider`·`dataset`은 앱의 metric label 값이다(앱이 기수를 책임진다). `interval_seconds`는
    정규 schedule에서 **가장 긴** tick 간격이다 — cron 식이 있으면 `from_cron`이 계산한다.
    """

    provider: str
    dataset: str
    interval_seconds: int
    policy: StallPolicy = DEFAULT_STALL_POLICY

    def __post_init__(self) -> None:
        for name in ("provider", "dataset"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value or value != value.strip():
                raise ValueError(f"{name}은 앞뒤 공백 없는 비어 있지 않은 문자열이어야 합니다.")
        if isinstance(self.interval_seconds, bool) or not isinstance(self.interval_seconds, int):
            raise ValueError("interval_seconds는 정수 초여야 합니다.")
        if not 0 < self.interval_seconds <= _MAX_INTERVAL_SECONDS:
            raise ValueError(f"interval_seconds는 1~{_MAX_INTERVAL_SECONDS}초여야 합니다.")
        if not isinstance(self.policy, StallPolicy):
            raise ValueError("policy는 StallPolicy여야 합니다.")
        self.policy.threshold_seconds(self.interval_seconds)  # 유한한 임계인지 미리 본다

    @property
    def stall_threshold_seconds(self) -> int:
        return self.policy.threshold_seconds(self.interval_seconds)

    @classmethod
    def from_cron(
        cls,
        provider: str,
        dataset: str,
        cron: str,
        *,
        policy: StallPolicy = DEFAULT_STALL_POLICY,
        gap: Literal["max", "min"] = "max",
        window_seconds: float | None = FIRST_RUN_WINDOW_SECONDS,
    ) -> ScheduledDataset:
        """cron 식(목록 포함)의 tick 간격으로 만든다. 해석할 수 없으면 ValueError.

        기본은 가장 긴 간격(`max`)이다 — 가장 성긴 구간에서도 정상 tick을 정지로 보지 않는다.
        `min`(가장 짧은 간격)은 더 일찍 울리는 대신 성긴 구간(야간 등)에서 오경보를 감수할 때만
        쓴다.

        `cron_period`는 시각대를 받지 않는다 — 일광 절약 시간이 있는 시각대의 전환일 간격은
        반영하지 않는다(한국 시각대는 무관).

        임계가 `window_seconds`(기본 7일 창) 이상이면 ValueError다 — 주·월 단위 schedule은 앱이 쓰는
        더 긴 창을 넘긴다(`validate_stall_window` 설명). None이면 검사하지 않는다.
        """
        period = cron_period(cron)
        if period is None:
            raise ValueError(f"cron 식 {cron!r}의 간격을 정할 수 없습니다.")
        if gap not in ("max", "min"):
            raise ValueError("gap은 'max' 또는 'min'이어야 합니다.")
        seconds = period.max_gap_seconds if gap == "max" else period.min_gap_seconds
        entry = cls(provider, dataset, max(1, math.ceil(seconds)), policy)
        if window_seconds is not None:
            validate_stall_window([entry], window_seconds=window_seconds)
        return entry


def _string_set(values: Iterable[str], name: str) -> frozenset[str]:
    if isinstance(values, (str, bytes)):
        raise ValueError(f"{name}은 문자열의 모음이어야 합니다(문자열 하나가 아님).")
    return frozenset(values)


def scheduled_datasets(
    entries: Iterable[ScheduledDataset], enabled_providers: Iterable[str]
) -> tuple[ScheduledDataset, ...]:
    """켜진 provider의 수집만(순서 유지). 끈 provider는 run이 없어도 정지가 아니다."""
    enabled = _string_set(enabled_providers, "enabled_providers")
    return tuple(entry for entry in entries if entry.provider in enabled)


def validate_stall_window(
    entries: Iterable[ScheduledDataset], *, window_seconds: float = FIRST_RUN_WINDOW_SECONDS
) -> None:
    """모든 임계가 창보다 짧은지 본다(아니면 ValueError). 앱 시작·시험에서 한 번 부른다.

    살아 있던 때가 창(`window_start`)보다 오래되면 `stalled_since`는 "켠 시각"(창 안 첫 run·관측
    시작)으로 넘어간다. 임계가 창 이상이면 정상 수집이 관측자 가동 시간만큼 늙어 보이거나(오경보),
    재시작이 나이를 지워 멈춘 수집이 조용하다(놓침). 창은 가장 큰 임계보다 길어야 한다.
    """
    window = _positive_seconds(window_seconds, "window_seconds")
    entries = tuple(entries)
    if not all(isinstance(entry, ScheduledDataset) for entry in entries):
        raise ValueError("entries는 ScheduledDataset의 모음이어야 합니다.")
    too_long = [
        f"{entry.provider}/{entry.dataset}({entry.stall_threshold_seconds}초)"
        for entry in entries
        if entry.stall_threshold_seconds >= window
    ]
    if too_long:
        raise ValueError(
            f"정지 임계가 창({int(window)}초) 이상입니다: {', '.join(too_long)} — 창을 늘린다."
        )


class SyncFreshness(NamedTuple):
    """수집 단위 하나의 정지 판정 원천(앱이 run·건너뜀 기록에서 읽는다)."""

    provider: str
    dataset: str
    #: 마지막 살아 있는 run(앱이 정한다 — Weather는 `success`·`partial`)의 **시작** 시각(창 없음).
    #: 시작 시각이라 긴 run이 임계 여유를 먹지 않는다.
    last_alive_at: datetime | None
    #: 마지막 의도된 건너뜀(run 없이 끝난 tick — credential 없음 등).
    last_skipped_at: datetime | None
    #: 살아 있던 때가 창 안에 없을 때만: 창 안 첫 run 시작(상태 무관).
    first_run_at: datetime | None
    #: 마지막 의도된 건너뜀의 이유.
    skip_reason: str | None = None
    #: 마지막 건너뜀 **뒤에** 시작한 마지막 run(상태 무관). 없으면 None.
    run_after_skip_at: datetime | None = None


class SyncStateSnapshot(NamedTuple):
    """scrape 한 번의 원천과 그 조회에 쓴 시각(창 경계를 조회와 같게 쓰려고 함께 돌려준다).

    `states`는 `(provider, dataset, 최근 끝난 run 상태, 저장 오류 문자열)` — 실패 상태 gauge
    (`failure_cause.CauseLabeler.failing_cause`)의 원천이다.
    """

    states: list[tuple[str, str, str, str | None]]
    freshness: list[SyncFreshness]
    now: datetime
    window_start: datetime


def skipping_reason(row: SyncFreshness | None, *, reasons: Iterable[str]) -> str | None:
    """지금 "건너뛰는 중"이면 그 이유(`reasons`에 없으면 `SKIP_OTHER`), 아니면 None.

    마지막 생존 신호가 살아 있는 run이 아니라 의도된 건너뜀일 때다. 정지 판정은 건너뜀을 살아
    있음으로 세므로, 운영 key를 잃어도 조용하지 않게 이 신호를 따로 낸다. 건너뜀 뒤에 **어떤**
    run이라도 시작했으면(예: key를 넣었는데 틀려 실패만 이어짐) 더 이상 건너뛰는 중이 아니다 — 그
    실패는 실패 상태 경보가 말한다. 반환값은 `reasons` 또는 `SKIP_OTHER`라 metric label로 써도
    기수가 닫혀 있다.
    """
    if row is None or row.last_skipped_at is None:
        return None
    skipped = _aware(row.last_skipped_at, "last_skipped_at")
    after = _optional_aware(row.run_after_skip_at, "run_after_skip_at")
    alive = _optional_aware(row.last_alive_at, "last_alive_at")
    if after is not None and after > skipped:
        return None
    if alive is not None and alive >= skipped:
        return None
    allowed = _string_set(reasons, "reasons")
    return row.skip_reason if row.skip_reason in allowed else SKIP_OTHER


def stalled_since(
    row: SyncFreshness | None, *, window_start: datetime, observed_since: datetime
) -> datetime:
    """나이를 셀 기준 시각.

    창(`window_start` 이후) 안에 살아 있던 때(run 시작·건너뜀 중 늦은 쪽)가 있으면 그 시각. 없으면
    (한 번도 살아 있지 못했거나 오래 꺼졌다 다시 켬) "켠 시각"을 보수적으로(늦게) 잡는다: 창 안 첫
    run 시작과 관측 시작(`observed_since`, 보통 API 프로세스 시작) 중 이른 쪽. 켠 직후 첫 tick
    전에 울리지 않는다. 대가: run이 하나도 없는 채 관측자가 임계보다 자주 재시작되면 울리지 않는다.
    """
    window = _aware(window_start, "window_start")
    observed = _aware(observed_since, "observed_since")
    if row is not None:
        alive = max(
            (
                moment
                for moment in (
                    _optional_aware(row.last_alive_at, "last_alive_at"),
                    _optional_aware(row.last_skipped_at, "last_skipped_at"),
                )
                if moment is not None
            ),
            default=None,
        )
        if alive is not None and alive >= window:
            return alive
        first = _optional_aware(row.first_run_at, "first_run_at")
        if first is not None:
            return min(first, observed)
    return observed


def last_alive_age_seconds(
    row: SyncFreshness | None,
    *,
    now: datetime,
    window_start: datetime,
    observed_since: datetime,
) -> float:
    """`stalled_since` 뒤 지난 초(음수는 0). 정지 gauge 값이다."""
    since = stalled_since(row, window_start=window_start, observed_since=observed_since)
    return max(0.0, (_aware(now, "now") - since).total_seconds())


@dataclass(frozen=True, slots=True)
class FreshnessInputs:
    """운영 콘솔 데이터셋 한 행의 신선도 근거.

    - `last_success_at`: 마지막으로 **완료된** 성공 수집(데이터가 그 시각까지 새롭다).
    - `failed`: 가장 최근에 끝난 시도가 실패했다(앱이 실패 상태를 정한다 — Weather는
      `failed`·`abandoned`·`canceled`, 오류 열이 있으면 실패인 앱도 있다).
    - `partial`: 가장 최근 시도가 부분 성공이었거나 완료 뒤 일부만 갱신됐다.
    - `skipped`: 마지막 생존 신호가 의도된 건너뜀이다(`skipping_reason`이 None이 아님).
    - `enabled`: 수집 정책이 꺼졌으면 False — 상태는 `disabled`이고 다른 근거는 보지 않는다.
    - `ever_attempted`: 시도(run·건너뜀)가 한 번이라도 있었나. False이고 성공·건너뜀도 없으면
      `never_run`. 모르면 None(그때는 `unknown`이 된다).
    - `next_due_at`: 앱이 아는 다음 예정 시각. 그 시각이 되면(`now >= next_due_at`) `due`(간격 대신
      또는 간격과 함께).
    - `consecutive_failures`: 마지막 성공 뒤 이어진 실패 수(0 이상). `failing_after_failures`와
      함께 쓴다. `failed`인데 0이면 1로 본다.
    """

    last_success_at: datetime | None
    failed: bool = False
    partial: bool = False
    skipped: bool = False
    enabled: bool = True
    ever_attempted: bool | None = None
    next_due_at: datetime | None = None
    consecutive_failures: int = 0

    def __post_init__(self) -> None:
        count = self.consecutive_failures
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("consecutive_failures는 0 이상의 정수여야 합니다.")
        for name in ("failed", "partial", "skipped", "enabled"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name}은 bool이어야 합니다.")
        if self.ever_attempted is not None and not isinstance(self.ever_attempted, bool):
            raise ValueError("ever_attempted는 bool 또는 None이어야 합니다.")
        _optional_aware(self.last_success_at, "last_success_at")
        _optional_aware(self.next_due_at, "next_due_at")


def freshness_state(
    inputs: FreshnessInputs,
    *,
    now: datetime,
    interval_seconds: float | None = None,
    sla_seconds: float | None = None,
    failing_after_failures: int | None = None,
) -> FreshnessStateValue:
    """신선도 상태 하나. 위에서 처음 맞는 것(나이 = `now - last_success_at`):

    1. `enabled`가 False → `disabled`.
    2. `ever_attempted`가 False이고 성공·건너뜀이 없다 → `never_run`.
    3. 건너뛰는 중 → 나이가 SLA 이상이면 `stale`, 아니면 `unknown`(건너뜀은 실패가 아니다).
    4. 실패이고 (성공이 없거나, SLA가 없거나, 나이가 SLA 이상이거나, 연속 실패가
       `failing_after_failures` 이상) → `failing`. SLA가 없으면 최근 실패만으로 `failing`이다.
       `failing_after_failures=1`은 "실패하면 곧바로 failing"이다.
    5. 성공이 없다 → `unknown`.
    6. SLA가 있고 나이가 SLA 이상 → `stale`.
    7. 나이가 간격 이상, `next_due_at`이 지남, 부분 성공, 또는 (SLA 안의) 실패 → `due`.
    8. 그 밖 → `fresh`.

    `interval_seconds`·`sla_seconds`는 0보다 큰 초 또는 None이다. SLA는 보통
    `ScheduledDataset.stall_threshold_seconds`, 간격은 `interval_seconds`다.
    `failing_after_failures`는 1 이상의 정수 또는 None(연속 실패 수를 보지 않음)이다.
    경계는 모두 "이상"이다(나이가 간격과 같으면 `due`).
    """
    current = _aware(now, "now")
    interval = None if interval_seconds is None else _positive_seconds(
        interval_seconds, "interval_seconds"
    )
    sla = None if sla_seconds is None else _positive_seconds(sla_seconds, "sla_seconds")
    if failing_after_failures is not None and (
        isinstance(failing_after_failures, bool)
        or not isinstance(failing_after_failures, int)
        or failing_after_failures < 1
    ):
        raise ValueError("failing_after_failures는 1 이상의 정수 또는 None이어야 합니다.")
    failures = max(inputs.consecutive_failures, 1) if inputs.failed else 0
    success = _optional_aware(inputs.last_success_at, "last_success_at")
    due_at = _optional_aware(inputs.next_due_at, "next_due_at")
    if not inputs.enabled:
        return "disabled"
    if inputs.ever_attempted is False and success is None and not inputs.skipped:
        return "never_run"
    age = None if success is None else (current - success).total_seconds()
    if inputs.skipped:
        return "stale" if age is not None and sla is not None and age >= sla else "unknown"
    if inputs.failed and (
        age is None
        or sla is None
        or age >= sla
        or (failing_after_failures is not None and failures >= failing_after_failures)
    ):
        return "failing"
    if age is None:
        return "unknown"
    if sla is not None and age >= sla:
        return "stale"
    if (
        (interval is not None and age >= interval)
        or (due_at is not None and current >= due_at)
        or inputs.partial
        or inputs.failed
    ):
        return "due"
    return "fresh"
