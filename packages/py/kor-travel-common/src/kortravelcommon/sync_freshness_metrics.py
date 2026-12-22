# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-weather@fe1e0dcf787e16ebe5da237d35fcf4754089ebd3 src/kortravelweather/metrics.py
# Derived-From: sync_failing_exposition, sync_freshness_exposition, METRIC_ERRORS(ktw_metrics_errors_total),
#   SYNC_FAILING_METRIC·SYNC_STATE_PAIRS_METRIC·SYNC_LAST_SUCCESS_AGE_METRIC·SYNC_STALL_THRESHOLD_METRIC·SYNC_SKIPPED_METRIC
# Modified: 2026-12-18 — `ktw_` 접두를 인자로, provider·dataset 라벨 정리 함수와 건너뜀 이유·원인 판정기를
#   주입으로 바꿨다. 선택 절대 시각 gauge(`include_timestamp`)를 더했다. 기본 출력은 weather와 바이트 동일하다.
"""수집 정지·신선도·실패 상태를 Prometheus 노출 텍스트로 만든다(extra ``prometheus``).

:mod:`kortravelcommon.sync_freshness`가 판정(표준 라이브러리)을, 이 모듈이 그 판정의 **scrape 한 번분
노출**을 맡는다. 이름은 ``{prefix}_…``이고 weather는 ``prefix="ktw"``다 — 기본 출력은 weather의
``sync_freshness_exposition``·``sync_failing_exposition``과 **바이트 동일**하다(원본 코드를 oracle로 둔
시험이 고정한다).

| 지표 | 라벨 | 뜻 |
|---|---|---|
| ``{p}_sync_last_success_age_seconds`` | provider, dataset | 마지막으로 살아 있던 때 뒤 지난 초(``last_alive_age_seconds``) |
| ``{p}_sync_stall_threshold_seconds`` | provider, dataset | 정지 임계(표의 값 그대로 — 경보 규칙은 비교만 한다) |
| ``{p}_sync_last_alive_timestamp_seconds`` | provider, dataset | (선택) 같은 기준 시각의 epoch 초 |
| ``{p}_sync_skipped`` | provider, dataset, reason | 마지막 생존 신호가 의도된 건너뜀이면 1 |
| ``{p}_sync_failing`` | provider, dataset, cause | 최근 끝난 run이 failed·partial이면 1 |
| ``{p}_sync_state_pairs`` | — | 읽은 provider/dataset 수 — 조회가 실패해 사라지면 ``absent()`` 경보가 잡는다 |
| ``{p}_metrics_errors_total`` | operation | 계측 오류(조회 실패로 gauge가 빠진 원인) |

**scrape 때 계산해서 낸다.** 공유 registry의 ``Gauge``가 아니라 scrape마다 새 ``CollectorRegistry``로
만든다 — 계산하지 않은 프로세스(예: Dagster code-server)가 같은 모듈을 import해 gauge를 0으로 내면
"방금 막 수집됐다"로 읽히거나(나이 0) "창이 막혔다"로 읽힌다. ``gauge_refresh_loop``처럼 값을 보존하는
갱신 루프로 나이를 내면 갱신이 멈춰도 나이가 오르지 않는다 — 부득이하면 ``include_timestamp=True``로
절대 시각을 내고 규칙에서 ``time() - ts``를 계산한다(PA-18).
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable, Iterable, Iterator
from datetime import datetime
from typing import TYPE_CHECKING, Final, TypeVar

from .failure_cause import CAUSE_NONE, DEFAULT_LABELER, CauseLabeler
from .sync_freshness import (
    ScheduledDataset,
    SyncFreshness,
    last_alive_age_seconds,
    skipping_reason,
    stalled_since,
)

if TYPE_CHECKING:
    from prometheus_client import CollectorRegistry, Counter

__all__ = [
    "collect_scrape_group",
    "metrics_errors_counter",
    "sync_failing_exposition",
    "sync_freshness_exposition",
]

_PREFIX = re.compile(r"[a-z][a-z0-9_]*")
_FAILING_STATUSES: Final = frozenset({"failed", "partial"})


_Samples = TypeVar("_Samples", bytes, list[str])


async def collect_scrape_group[Samples: (bytes, list[str])](
    collect: Callable[[], Awaitable[_Samples]], *, on_error: Callable[[], None]
) -> _Samples | None:
    """한 scrape의 선택 지표 묶음만 읽는다. 실패한 묶음은 노출에서 통째로 뺀다.

    조회와 렌더링을 한 함수 안에서 끝낸다. 성공한 빈 결과와 달리 실패는
    None이다. 오류 횟수는 앱이 미리 정한 operation으로 한 번만 올린다.
    취소와 오류 기록기 자체의 실패는 전파한다. 인증·기본 지표에는 쓰지 않는다.
    """
    try:
        return await collect()
    except Exception:
        on_error()
        return None


def _identity(value: object) -> str:
    return str(value)


def _prefix(prefix: str) -> str:
    if not isinstance(prefix, str) or _PREFIX.fullmatch(prefix) is None:
        raise ValueError("prefix는 소문자·숫자·밑줄로 된 지표 접두(예: 'ktw')여야 합니다.")
    return prefix


def metrics_errors_counter(prefix: str, registry: CollectorRegistry) -> Counter:
    """``{prefix}_metrics_errors_total{operation}`` — 삼킨 계측 오류를 센다(weather ``ktw_metrics_errors_total``).

    scrape 때 계산하는 gauge의 조회가 실패하면 gauge가 통째로 사라진다. 그 원인(``operation``)을
    이 counter가 남기고, 사라짐 자체는 ``{prefix}_sync_state_pairs``의 ``absent()`` 경보가 잡는다.
    """
    from prometheus_client import Counter

    return Counter(
        f"{_prefix(prefix)}_metrics_errors_total",
        "Instrumentation errors swallowed to keep the data path healthy.",
        ("operation",),
        registry=registry,
    )


def sync_failing_exposition(
    prefix: str,
    states: Iterable[tuple[str, str, str, str | None]],
    *,
    labeler: CauseLabeler = DEFAULT_LABELER,
    provider_label: Callable[[object], str] = _identity,
    dataset_label: Callable[[object], str] = _identity,
) -> bytes:
    """scrape 한 번분 ``{prefix}_sync_failing{provider,dataset,cause}``·``{prefix}_sync_state_pairs``.

    ``states``는 ``(provider, dataset, 최근 끝난 run 상태, 저장 오류 문자열)``
    (:class:`kortravelcommon.sync_freshness.SyncStateSnapshot` ``.states``)다. 상태 gauge다:
    최근 끝난 run이 ``failed``·``partial``이면 1(``cause``는 닫힌 어휘 —
    ``labeler.failing_cause``), 아니면 ``cause="none"``에 0. 같은 원인으로 실패가 이어지는 동안 1로
    머물러 경보가 한 번 울리고, 성공 run이 끝나면 풀린다. ``labeler``는 확장 원인을 저장하는 앱이 넘긴다
    (기본 판정기는 확장 라벨을 모른다). 라벨 값은 ``provider_label``·``dataset_label``로 정리한다
    (앱의 허용 목록 — 기수를 닫는다).
    """
    from prometheus_client import CollectorRegistry, generate_latest
    from prometheus_client.core import GaugeMetricFamily

    name = _prefix(prefix)
    failing_metric = f"{name}_sync_failing"
    pairs_metric = f"{name}_sync_state_pairs"
    merged: dict[tuple[str, str, str], int] = {}
    pairs = 0
    for provider, dataset, status, error in states:
        pairs += 1
        if status in _FAILING_STATUSES:
            cause = labeler.failing_cause(error, partial=status == "partial")
            value = 1
        else:
            cause, value = CAUSE_NONE, 0
        key = (provider_label(provider), dataset_label(dataset), cause)
        merged[key] = max(merged.get(key, 0), value)
    registry = CollectorRegistry(auto_describe=False)

    class _SyncFailing:
        def collect(self) -> Iterator[GaugeMetricFamily]:
            family = GaugeMetricFamily(
                failing_metric,
                "1 while the latest finished sync run of a provider/dataset failed or was "
                "partial, labelled with its failure cause label; 0 after a success.",
                labels=("provider", "dataset", "cause"),
            )
            for (provider, dataset, cause), value in sorted(merged.items()):
                family.add_metric((provider, dataset, cause), value)
            yield family
            yield GaugeMetricFamily(
                pairs_metric,
                f"Provider/dataset pairs read for {failing_metric} in this scrape.",
                value=pairs,
            )

    registry.register(_SyncFailing())
    return generate_latest(registry)


def sync_freshness_exposition(
    prefix: str,
    scheduled: Iterable[ScheduledDataset],
    rows: Iterable[SyncFreshness],
    *,
    now: datetime,
    window_start: datetime,
    observed_since: datetime,
    skip_reasons: Iterable[str] = (),
    include_timestamp: bool = False,
    provider_label: Callable[[object], str] = _identity,
    dataset_label: Callable[[object], str] = _identity,
) -> bytes:
    """scrape 한 번분 ``{prefix}_sync_last_success_age_seconds``·``…_stall_threshold_seconds``·``…_sync_skipped``.

    ``scheduled``는 켜진 정규 수집(:func:`kortravelcommon.sync_freshness.scheduled_datasets`), ``rows``는
    그 pair들의 원천(:class:`SyncFreshness`), ``skip_reasons``는 앱의 닫힌 건너뜀 이유 목록이다.
    나이는 마지막으로 살아 있던 때 — 성공·부분 성공 run 시작 또는 의도된 건너뜀 — 뒤 지난 초이고, 그
    시각이 ``window_start``보다 오래됐거나 없으면 "켠 시각"부터 센다(:func:`stalled_since`).
    임계 gauge는 표의 값을 그대로 싣는다 — 경보 규칙은 둘을 비교만 하고 숫자를 갖지 않는다.
    ``{prefix}_sync_skipped{reason}``는 마지막 생존 신호가 의도된 건너뜀이면 1(그 이유), 아니면
    ``reason="none"``에 0이다. 정지 판정은 건너뜀을 살아 있음으로 세므로, 운영 key를 잃어 run 없이
    건너뛰는 상태를 따로 낸다.

    ``include_timestamp=True``면 ``{prefix}_sync_last_alive_timestamp_seconds``(나이의 기준 시각, epoch 초)를
    더한다. 기본은 끈다 — weather와 같은 출력.
    """
    from prometheus_client import CollectorRegistry, generate_latest
    from prometheus_client.core import GaugeMetricFamily

    name = _prefix(prefix)
    reasons = tuple(skip_reasons)
    found = {(row.provider, row.dataset): row for row in rows}
    skipped: dict[tuple[str, str, str], int] = {}
    ages: dict[tuple[str, str], float] = {}
    thresholds: dict[tuple[str, str], float] = {}
    stamps: dict[tuple[str, str], float] = {}
    for entry in scheduled:
        row = found.get((entry.provider, entry.dataset))
        age_seconds = last_alive_age_seconds(
            row, now=now, window_start=window_start, observed_since=observed_since
        )
        key = (provider_label(entry.provider), dataset_label(entry.dataset))
        ages[key] = max(ages.get(key, 0.0), age_seconds)
        thresholds[key] = float(entry.stall_threshold_seconds)
        if include_timestamp:
            since = stalled_since(row, window_start=window_start, observed_since=observed_since)
            stamps[key] = min(stamps.get(key, float("inf")), since.timestamp())
        reason = skipping_reason(row, reasons=reasons)
        skip_key = (*key, reason or "none")
        skipped[skip_key] = max(skipped.get(skip_key, 0), 1 if reason else 0)
    registry = CollectorRegistry(auto_describe=False)

    class _SyncFreshness:
        def collect(self) -> Iterator[GaugeMetricFamily]:
            age = GaugeMetricFamily(
                f"{name}_sync_last_success_age_seconds",
                "Seconds since a scheduled, enabled provider/dataset was last alive: the start "
                "of its latest success or partial sync run, or its latest intended skip "
                "(none within the window: since enable, approximated).",
                labels=("provider", "dataset"),
            )
            threshold = GaugeMetricFamily(
                f"{name}_sync_stall_threshold_seconds",
                "Collection stall threshold of a scheduled, enabled provider/dataset: 3x its "
                "longest regular schedule gap, at least 90 minutes.",
                labels=("provider", "dataset"),
            )
            for key in sorted(ages):
                age.add_metric(key, ages[key])
                threshold.add_metric(key, thresholds[key])
            yield age
            yield threshold
            if include_timestamp:
                stamp = GaugeMetricFamily(
                    f"{name}_sync_last_alive_timestamp_seconds",
                    "Unix time of the moment its age is counted from (last alive, or since enable).",
                    labels=("provider", "dataset"),
                )
                for key in sorted(stamps):
                    stamp.add_metric(key, stamps[key])
                yield stamp
            skipping = GaugeMetricFamily(
                f"{name}_sync_skipped",
                "1 while a scheduled, enabled provider/dataset's latest sign of life is an "
                "intended skip (no run: credential_missing, mid_targets_missing); 0 otherwise.",
                labels=("provider", "dataset", "reason"),
            )
            for skip_key in sorted(skipped):
                skipping.add_metric(skip_key, skipped[skip_key])
            yield skipping

    registry.register(_SyncFreshness())
    return generate_latest(registry)
