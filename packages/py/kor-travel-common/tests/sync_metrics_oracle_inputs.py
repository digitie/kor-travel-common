# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""weather oracle과 `sync_freshness_metrics` 시험이 함께 쓰는 입력(고정 시각, 고정 값)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from kortravelcommon.failure_cause import with_cause_prefix
from kortravelcommon.sync_freshness import ScheduledDataset, StallPolicy, SyncFreshness

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
WINDOW_START = NOW - timedelta(days=7)
OBSERVED_SINCE = NOW - timedelta(hours=3)
SKIP_REASONS = ("credential_missing", "mid_targets_missing")


def _ago(**delta: float) -> datetime:
    return NOW - timedelta(**delta)


def scheduled() -> list[ScheduledDataset]:
    return [
        ScheduledDataset("khoa_beach_index", "beach_index", 3600),
        ScheduledDataset("open_meteo_current", "current", 300),
        ScheduledDataset("weatherapi_forecast", "forecast", 86400, StallPolicy(multiplier=2, min_seconds=3600)),
        ScheduledDataset("krex_restarea_weather", "restarea", 7200),
        ScheduledDataset("tomorrow_io_realtime", "realtime", 1800),
        # 같은 라벨로 줄어드는 두 번째 항목(max 병합)
        ScheduledDataset("khoa_beach_index", "beach_index", 7200),
    ]


def rows() -> list[SyncFreshness]:
    return [
        # 2시간 전에 살아 있었다
        SyncFreshness("khoa_beach_index", "beach_index", _ago(hours=2), None, None),
        # 건너뜀(credential_missing)이 마지막 신호
        SyncFreshness("weatherapi_forecast", "forecast", _ago(days=2), _ago(minutes=30), None,
                      skip_reason="credential_missing"),
        # 등록되지 않은 건너뜀 이유 → other
        SyncFreshness("krex_restarea_weather", "restarea", None, _ago(hours=1), None, skip_reason="surprise"),
        # 창 밖 오래된 신호, 창 안 첫 run만 있다
        SyncFreshness("tomorrow_io_realtime", "realtime", _ago(days=30), None, _ago(hours=5)),
        # open_meteo_current는 행이 없다 → 관측 시작부터
    ]


def states() -> list[tuple[str, str, str, str | None]]:
    return [
        ("khoa_beach_index", "beach_index", "success", None),
        ("open_meteo_current", "current", "failed", with_cause_prefix("timeout", "boom")),
        ("weatherapi_forecast", "forecast", "failed", "RuntimeError: unlabelled"),
        ("krex_restarea_weather", "restarea", "partial", None),
        ("tomorrow_io_realtime", "realtime", "failed", with_cause_prefix("timeout", "again")),
        ("tomorrow_io_realtime", "realtime", "success", None),
        ("khoa_beach_index", "beach_index", "running", None),
    ]
