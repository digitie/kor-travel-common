# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-weather@3f02ae459016251f844e708d341c2438999d8ae7 src/kortravelweather/sync_freshness.py
# Derived-From: skipping_reason, stalled_since, ScheduledDataset.stall_threshold_seconds; 같은 커밋의
#   src/kortravelweather/sync_failure.py(failure_signature, signature_of),
#   src/kortravelweather/metrics.py(sync_failing_exposition의 cause 선택),
#   packages/kor-travel-weather-api/src/kortravelweather_api/ops_query.py(상태 판정) — 시험 oracle로만
# Modified: 2026-12-18 — Weather 표·상수 의존을 걷어내고 oracle 함수로 묶었다.
"""Weather 대응 시험 — common이 Weather의 두 모듈을 1:1로 대신하는지 원래 코드(oracle)와 비교한다.

- 정지 판정(`stalled_since`·`skipping_reason`·임계)과 운영 콘솔 상태 판정은 **같은 입력에 같은
  출력**이어야 한다(무작위 입력 수천 개).
- 실패 상태 gauge는 값(0/1)과 상태 라벨(`none`·`partial`·`unclassified`)이 같고, 원인 라벨만
  "예외 클래스 이름:종류" 서명에서 닫힌 어휘로 바뀐다(의도된 변화 — 아래 대응표가 정본이다).
"""

from __future__ import annotations

import random
import re
from datetime import UTC, datetime, timedelta
from typing import Literal

import pytest

from kortravelcommon.failure_cause import (
    CAUSE_NONE,
    DEFAULT_LABELER,
    failing_cause,
    failure_cause_label,
    with_cause_prefix,
)
from kortravelcommon.sync_freshness import (
    FreshnessInputs,
    ScheduledDataset,
    SyncFreshness,
    freshness_state,
    skipping_reason,
    stalled_since,
)

# ── Weather oracle(원래 코드 그대로) ────────────────────────────────────

_UNSAFE = re.compile(r"[^A-Za-z0-9_.:-]")
_OLD_PREFIX = re.compile(r"^\[(?P<signature>[A-Za-z0-9_.:-]{1,80})\] ")
_FAILING_STATUSES = frozenset({"failed", "partial"})
SKIP_REASONS = frozenset({"credential_missing", "mid_targets_missing"})


def old_failure_signature(exc: BaseException) -> str:
    name = type(exc).__name__
    for attribute in ("failure_kind", "code", "result_code"):
        kind = getattr(exc, attribute, None)
        if isinstance(kind, str) and kind.strip():
            return _UNSAFE.sub("_", f"{name}:{kind.strip()}")[:80]
    return _UNSAFE.sub("_", name)[:80]


def old_signature_of(error: str | None) -> str | None:
    if not error:
        return None
    match = _OLD_PREFIX.match(error)
    return match.group("signature") if match else None


def old_failing(status: str, error: str | None) -> tuple[str, int]:
    """`sync_failing_exposition`의 (cause, value) 선택."""
    if status in _FAILING_STATUSES:
        cause = "partial" if status == "partial" else (old_signature_of(error) or "unclassified")
        return cause, 1
    return "none", 0


def old_threshold(interval: int) -> int:
    return max(3 * interval, 90 * 60)


def old_skipping_reason(row: SyncFreshness | None) -> str | None:
    if row is None or row.last_skipped_at is None:
        return None
    if row.run_after_skip_at is not None and row.run_after_skip_at > row.last_skipped_at:
        return None
    if row.last_alive_at is not None and row.last_alive_at >= row.last_skipped_at:
        return None
    return row.skip_reason if row.skip_reason in SKIP_REASONS else "other"


def old_stalled_since(
    row: SyncFreshness | None, *, window_start: datetime, observed_since: datetime
) -> datetime:
    if row is not None:
        alive = max(
            (moment for moment in (row.last_alive_at, row.last_skipped_at) if moment is not None),
            default=None,
        )
        if alive is not None and alive >= window_start:
            return alive
        if row.first_run_at is not None:
            return min(row.first_run_at, observed_since)
    return observed_since


OldState = Literal["fresh", "due", "stale", "failing", "unknown"]


def old_ops_state(
    *, skipped: bool, failed: bool, partial: bool, age: float | None, interval: int, sla: int
) -> OldState:
    if skipped:
        return "stale" if age is not None and age >= sla else "unknown"
    if failed and (age is None or age >= sla):
        return "failing"
    if age is None:
        return "unknown"
    if age >= sla:
        return "stale"
    if age >= interval or partial or failed:
        return "due"
    return "fresh"


# ── 정지 판정: 같은 입력에 같은 출력 ────────────────────────────────────

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
WINDOW_START = NOW - timedelta(hours=7 * 24)
WEATHER_INTERVALS = (3600, 3 * 3600, 24 * 3600, 5 * 60, 12 * 3600)


@pytest.mark.parametrize("interval", [*WEATHER_INTERVALS, 1, 60, 1799, 1800, 1801, 7 * 24 * 3600])
def test_thresholds_match(interval: int) -> None:
    assert ScheduledDataset("p", "d", interval).stall_threshold_seconds == old_threshold(interval)


@pytest.mark.parametrize("seed", range(6))
def test_stall_and_skip_match_on_random_rows(seed: int) -> None:
    rng = random.Random(seed)

    def moment() -> datetime | None:
        if rng.random() < 0.25:
            return None
        # 경계(창 시작·서로 같은 시각)를 자주 고른다
        return rng.choice([
            WINDOW_START, WINDOW_START - timedelta(seconds=1), NOW,
            NOW - timedelta(seconds=rng.randint(0, 9 * 24 * 3600)),
        ])

    for _ in range(2000):
        skipped = moment()
        row = SyncFreshness(
            "python-kma-api", "kma_mid_forecast", moment(), skipped, moment(),
            rng.choice([None, "credential_missing", "mid_targets_missing", "other", "x"]),
            rng.choice([None, skipped, moment()]),
        )
        observed = rng.choice([NOW, NOW - timedelta(hours=rng.randint(0, 300))])
        candidate = rng.choice([row, None])
        assert stalled_since(
            candidate, window_start=WINDOW_START, observed_since=observed
        ) == old_stalled_since(candidate, window_start=WINDOW_START, observed_since=observed)
        assert skipping_reason(candidate, reasons=SKIP_REASONS) == old_skipping_reason(candidate)


@pytest.mark.parametrize("seed", range(6))
def test_ops_console_state_matches(seed: int) -> None:
    rng = random.Random(500 + seed)
    for _ in range(3000):
        interval = rng.choice(WEATHER_INTERVALS)
        sla = old_threshold(interval)
        age = rng.choice([None, 0, interval, sla, interval - 1, sla - 1,
                          rng.uniform(0, 3 * sla)])
        skipped, failed, partial = (rng.random() < 0.3 for _ in range(3))
        expected = old_ops_state(
            skipped=skipped, failed=failed, partial=partial, age=age, interval=interval, sla=sla
        )
        success = None if age is None else NOW - timedelta(seconds=age)
        got = freshness_state(
            FreshnessInputs(last_success_at=success, failed=failed, partial=partial,
                            skipped=skipped),
            now=NOW, interval_seconds=interval, sla_seconds=sla,
        )
        assert got == expected


# ── 실패 상태 gauge ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("status", "error"),
    [("success", None), ("success", "[timeout] x"), ("partial", "x"), ("partial", None),
     ("failed", None), ("failed", "legacy text"), ("failed", ""), ("running", "x")],
)
def test_state_labels_and_values_match(status: str, error: str | None) -> None:
    old_cause, old_value = old_failing(status, error)
    if status in _FAILING_STATUSES:
        new = failing_cause(error, partial=status == "partial")
        assert (new, 1) == (old_cause, old_value)
    else:
        assert (CAUSE_NONE, 0) == (old_cause, old_value)


def test_new_prefix_replaces_the_old_signature() -> None:
    exc = _lib("krforest.exceptions", "ForestParseError", failure_kind="envelope")
    old = f"[{old_failure_signature(exc)}] totalCount=40"
    new = with_cause_prefix(exc, "totalCount=40")
    assert old == "[ForestParseError:envelope] totalCount=40"
    assert new == "[parse] totalCount=40"
    assert failing_cause(new) == "parse"
    # 배포 전에 쓴 옛 행(창 48시간)은 다시 계산하지 않는다 — unclassified로 보인다.
    assert failing_cause(old) == "unclassified"
    # 메시지와 무관하다(옛 서명과 같은 성질)
    assert with_cause_prefix(exc, "totalCount=41 page 2").startswith("[parse] ")


# ── 대응표: Weather가 실제로 보는 예외 → 옛 서명 → 새 라벨 ─────────────


class _Lib(Exception):
    def __init__(self, msg: str = "", **attrs: object) -> None:
        super().__init__(msg)
        for key, value in attrs.items():
            setattr(self, key, value)


def _lib(module: str, name: str, **attrs: object) -> BaseException:
    return type(name, (_Lib,), {"__module__": module})("m", **attrs)


#: (예외, 옛 서명, 새 라벨). Weather 경보 규칙 갱신(`.*SchemaDriftError.*` → `schema_drift`)과
#: 대시보드 라벨 변경의 근거다.
MIGRATION_TABLE: list[tuple[BaseException, str, str]] = [
    (_lib("krforest.exceptions", "ForestParseError", failure_kind="envelope"),
     "ForestParseError:envelope", "parse"),
    (_lib("krforest.exceptions", "ForestSchemaDriftError", failure_kind="schema_drift"),
     "ForestSchemaDriftError:schema_drift", "schema_drift"),
    (_lib("krex.exceptions", "KrexSchemaDriftError", code="ENVELOPE_DRIFT"),
     "KrexSchemaDriftError:ENVELOPE_DRIFT", "schema_drift"),
    (_lib("krex.exceptions", "KrexTimeoutError"), "KrexTimeoutError", "unknown"),
    (_lib("krex.exceptions", "KrexAuthError", code="AUTH"), "KrexAuthError:AUTH",
     "upstream_error"),
    (_lib("kma.exceptions", "KmaServerError", failure_kind="server", retryable=True),
     "KmaServerError:server", "upstream_error"),
    (_lib("kma.exceptions", "KmaAuthError", failure_kind="auth"), "KmaAuthError:auth", "auth"),
    (_lib("kma.exceptions", "KmaRequestError", failure_kind="request", status_code=404),
     "KmaRequestError:request", "http_4xx"),
    (_lib("kma.exceptions", "KmaParseError", failure_kind="parse"), "KmaParseError:parse",
     "parse"),
    (_lib("khoa.exceptions", "KhoaRateLimitError", failure_kind="rate_limit"),
     "KhoaRateLimitError:rate_limit", "quota"),
    (_lib("khoa.exceptions", "KhoaNoDataError", failure_kind="no_data"),
     "KhoaNoDataError:no_data", "upstream_empty"),
    (_lib("airkorea.exceptions", "AirKoreaNetworkError"), "AirKoreaNetworkError", "unknown"),
    (TimeoutError("read"), "TimeoutError", "timeout"),
    (ConnectionResetError("reset"), "ConnectionResetError", "network"),
    (ValueError("bad"), "ValueError", "unknown"),
]


@pytest.mark.parametrize(("exc", "old", "new"), MIGRATION_TABLE)
def test_migration_table(exc: BaseException, old: str, new: str) -> None:
    assert old_failure_signature(exc) == old
    assert failure_cause_label(exc) == new


def test_weather_declarations_close_the_unknown_gaps() -> None:
    """`failure_kind` 없이 클래스로만 원인을 말하는 lib(krex·airkorea)는 Weather가 형식을 선언."""
    weather = DEFAULT_LABELER.extend(type_labels={
        ("krex", "KrexTimeoutError"): "timeout",
        ("krex", "KrexNetworkError"): "network",
        ("krex", "KrexAuthError"): "auth",
        ("airkorea", "AirKoreaNetworkError"): "network",
    })
    labels = {old: weather.label(exc) for exc, old, _ in MIGRATION_TABLE}
    assert labels["KrexTimeoutError"] == "timeout"
    assert labels["KrexAuthError:AUTH"] == "auth"
    assert labels["AirKoreaNetworkError"] == "network"
    # 형식 변경 판정은 선언보다 늦지만 선언이 없는 형식에는 그대로다
    assert labels["KrexSchemaDriftError:ENVELOPE_DRIFT"] == "schema_drift"
