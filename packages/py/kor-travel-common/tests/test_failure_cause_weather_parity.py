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
    DEFAULT_KIND_LABELS,
    DEFAULT_LABELER,
    failing_cause,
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


# ── Weather 채택 판정기(설계 문서 §7의 권장 선언 그대로) ────────────────


class _Lib(Exception):
    def __init__(self, msg: str = "", **attrs: object) -> None:
        super().__init__(msg)
        for key, value in attrs.items():
            setattr(self, key, value)


def _cls(module: str, name: str, *bases: type) -> type:
    return type(name, bases or (_Lib,), {"__module__": module})


# python-krex-api 계층(krex/exceptions.py, 같은 MRO). 속성은 실제 lib처럼 `code`·`http_status`.
KrexError = _cls("krex.exceptions", "KrexError")
KrexAuthError = _cls("krex.exceptions", "KrexAuthError", KrexError)
KrexQuotaExceededError = _cls("krex.exceptions", "KrexQuotaExceededError", KrexError)
KrexBadRequestError = _cls("krex.exceptions", "KrexBadRequestError", KrexError)
KrexMissingParameterError = _cls("krex.exceptions", "KrexMissingParameterError",
                                 KrexBadRequestError)
KrexNotFoundError = _cls("krex.exceptions", "KrexNotFoundError", KrexError)
KrexServerError = _cls("krex.exceptions", "KrexServerError", KrexError)
KrexParseError = _cls("krex.exceptions", "KrexParseError", KrexError)
KrexSchemaDriftError = _cls("krex.exceptions", "KrexSchemaDriftError", KrexParseError)
KrexNetworkError = _cls("krex.exceptions", "KrexNetworkError", KrexError)
KrexTimeoutError = _cls("krex.exceptions", "KrexTimeoutError", KrexNetworkError)
KrexServiceUnavailableError = _cls("krex.exceptions", "KrexServiceUnavailableError",
                                   KrexServerError, KrexTimeoutError)
KrexConnectionError = _cls("krex.exceptions", "KrexConnectionError", KrexNetworkError)
KrexConfigError = _cls("krex.exceptions", "KrexConfigError", KrexError)
# python-krforest-api: 모든 예외가 `failure_kind`를 싣는다.
ForestApiError = _cls("krforest.exceptions", "ForestApiError")
ForestParseError = _cls("krforest.exceptions", "ForestParseError", ForestApiError)
ForestSchemaDriftError = _cls("krforest.exceptions", "ForestSchemaDriftError", ForestParseError)
ForestRateLimitError = _cls("krforest.exceptions", "ForestRateLimitError", ForestApiError)
ForestServerError = _cls("krforest.exceptions", "ForestServerError", ForestApiError)
# python-khoa-api
KhoaError = _cls("khoa.exceptions", "KhoaError")
KhoaNoDataError = _cls("khoa.exceptions", "KhoaNoDataError", KhoaError)
KhoaAuthError = _cls("khoa.exceptions", "KhoaAuthError", KhoaError)
# Weather 자체 예외(kortravelweather.providers.*)
ProviderError = _cls("kortravelweather.providers.base", "ProviderError", RuntimeError)
ProviderSchemaDriftError = _cls("kortravelweather.providers.base", "ProviderSchemaDriftError",
                                ProviderError)
UpstreamBlocked = _cls("kortravelweather.providers.krex", "UpstreamBlocked", RuntimeError)
DustPageEmpty = type("DustPageEmpty", (RuntimeError,), {
    "__module__": "kortravelweather.providers.krforest_dust", "failure_kind": "empty_page"})


def _make(klass: type, **attrs: object) -> BaseException:
    exc = klass("m")
    for key, value in attrs.items():
        setattr(exc, key, value)
    return exc


_LEGACY_CLASS = {
    "KrexError": "upstream_error", "KrexPartialParseError": "parse",
    "UpstreamBlocked": "upstream_blocked",
    "KrexQuotaExceededError": "quota", "KrexNotFoundError": "upstream_empty",
    "KrexBadRequestError": "invalid_request", "KrexMissingParameterError": "invalid_request",
    "KrexInvalidParameterError": "invalid_request", "KrexAuthError": "auth",
    "KrexConfigError": "config", "KrexParseError": "parse", "KrexTimeoutError": "timeout",
    "KrexNetworkError": "network", "KrexConnectionError": "network",
    "KrexServerError": "upstream_error", "KrexServiceUnavailableError": "upstream_error",
}


def weather_legacy_cause(signature: str) -> str | None:
    """옛 `[클래스:종류]` 서명 → 새 라벨(설계 문서 §7). 형식 변경은 경보 연속성의 핵심이다."""
    name, _, kind = signature.partition(":")
    if name.endswith("SchemaDriftError") or kind == "schema_drift":
        return "schema_drift"
    if name in _LEGACY_CLASS:
        return _LEGACY_CLASS[name]
    # failure_kind는 판정기와 같은 표로 읽는다(손으로 쓴 부분 표를 두지 않는다).
    return WEATHER_CAUSES_BASE.kind_labels.get(kind) or DEFAULT_KIND_LABELS.get(kind)


WEATHER_CAUSES_BASE = DEFAULT_LABELER.extend(
    labels=["upstream_blocked"],
    type_labels={
        ("kortravelweather", "UpstreamBlocked"): "upstream_blocked",
        ("krex", "KrexQuotaExceededError"): "quota",
        ("krex", "KrexNotFoundError"): "upstream_empty",
        ("krex", "KrexBadRequestError"): "invalid_request",
        ("krex", "KrexAuthError"): "auth",
        ("krex", "KrexConfigError"): "config",
        ("krex", "KrexParseError"): "parse",
        ("krex", "KrexServerError"): "upstream_error",
        ("krex", "KrexTimeoutError"): "timeout",
        ("krex", "KrexNetworkError"): "network",
    },
    kind_labels={"empty_page": "upstream_empty"},
)
WEATHER_CAUSES = WEATHER_CAUSES_BASE.extend(legacy_prefix=weather_legacy_cause)


def new_failing(status: str, error: str | None) -> tuple[str, int]:
    """권장 대체: `sync_failing_exposition`의 (cause, value) 선택."""
    if status in _FAILING_STATUSES:
        return WEATHER_CAUSES.failing_cause(error, partial=status == "partial"), 1
    return CAUSE_NONE, 0


# ── 실패 상태 gauge ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("status", "error"),
    [("success", None), ("success", "[timeout] x"), ("partial", "x"), ("partial", None),
     ("partial", "[ForestParseError:envelope] x"), ("failed", None), ("failed", "legacy text"),
     ("failed", ""), ("running", "x"), ("canceled", "[timeout] x")],
)
def test_state_labels_and_values_match(status: str, error: str | None) -> None:
    assert new_failing(status, error) == old_failing(status, error)


def test_new_prefix_replaces_the_old_signature() -> None:
    exc = _make(ForestParseError, failure_kind="envelope")
    old = f"[{old_failure_signature(exc)}] totalCount=40"
    new = WEATHER_CAUSES.with_prefix(exc, "totalCount=40")
    assert old == "[ForestParseError:envelope] totalCount=40"
    assert new == "[parse] totalCount=40"
    assert new_failing("failed", new) == ("parse", 1)
    # 배포 전에 쓴 옛 행은 legacy_prefix로 같은 라벨이 된다 — 배포 때 cause가 한 번만 바뀐다.
    assert new_failing("failed", old) == ("parse", 1)
    # 메시지와 무관하다(옛 서명과 같은 성질)
    assert WEATHER_CAUSES.with_prefix(exc, "totalCount=41 page 2").startswith("[parse] ")
    # 기본 판정기는 옛 형식을 모른다(legacy_prefix가 없으면 unclassified).
    assert failing_cause(old) == "unclassified"


# ── 대응표: Weather가 원인 태그를 붙이는 예외 → 옛 서명 → 새 라벨 ──────

#: (예외, 옛 서명, 새 라벨). 원인 태그는 지역 원천(krforest·khoa·krex, `regional_sources`)만 붙인다.
#: Weather 경보 규칙 갱신(`.*SchemaDriftError.*` → `schema_drift`)과 대시보드 라벨 변경의 근거다.
MIGRATION_TABLE: list[tuple[BaseException, str, str]] = [
    (_make(ForestParseError, failure_kind="envelope"), "ForestParseError:envelope", "parse"),
    (_make(ForestSchemaDriftError, failure_kind="schema_drift"),
     "ForestSchemaDriftError:schema_drift", "schema_drift"),
    (_make(ForestRateLimitError, failure_kind="rate_limit"), "ForestRateLimitError:rate_limit",
     "quota"),
    (_make(ForestServerError, failure_kind="server"), "ForestServerError:server",
     "upstream_error"),
    (_make(KhoaNoDataError, failure_kind="no_data"), "KhoaNoDataError:no_data", "upstream_empty"),
    (_make(KhoaAuthError, failure_kind="auth"), "KhoaAuthError:auth", "auth"),
    (_make(KrexSchemaDriftError, code="ENVELOPE_DRIFT"), "KrexSchemaDriftError:ENVELOPE_DRIFT",
     "schema_drift"),
    (_make(KrexSchemaDriftError, code="SCHEMA_DRIFT"), "KrexSchemaDriftError:SCHEMA_DRIFT",
     "schema_drift"),
    (_make(KrexQuotaExceededError, code="EXCEEDED_LIMIT"),
     "KrexQuotaExceededError:EXCEEDED_LIMIT", "quota"),
    (_make(KrexNotFoundError, code="NO_DATA"), "KrexNotFoundError:NO_DATA", "upstream_empty"),
    (_make(KrexMissingParameterError, code="INVALID_REQUEST_PARAMETER"),
     "KrexMissingParameterError:INVALID_REQUEST_PARAMETER", "invalid_request"),
    (_make(KrexAuthError, code="SERVICE_KEY_IS_NOT_REGISTERED_ERROR", http_status=200),
     "KrexAuthError:SERVICE_KEY_IS_NOT_REGISTERED_ERROR", "auth"),
    (_make(KrexParseError), "KrexParseError", "parse"),
    (_make(KrexServerError), "KrexServerError", "upstream_error"),
    (_make(KrexServiceUnavailableError, http_status=503), "KrexServiceUnavailableError",
     "upstream_error"),
    (_make(KrexTimeoutError), "KrexTimeoutError", "timeout"),
    (_make(KrexConnectionError), "KrexConnectionError", "network"),
    (_make(KrexConfigError), "KrexConfigError", "config"),
    (_make(UpstreamBlocked, failure_kind="upstream_blocked", http_status=403),
     "UpstreamBlocked:upstream_blocked", "upstream_blocked"),
    (_make(UpstreamBlocked, failure_kind="upstream_blocked", http_status=400),
     "UpstreamBlocked:upstream_blocked", "upstream_blocked"),
    (DustPageEmpty("m"), "DustPageEmpty:empty_page", "upstream_empty"),
    (_make(ProviderSchemaDriftError, code="schema_drift"),
     "ProviderSchemaDriftError:schema_drift", "schema_drift"),
    (TimeoutError("read"), "TimeoutError", "timeout"),
    (ConnectionResetError("reset"), "ConnectionResetError", "network"),
]


@pytest.mark.parametrize(("exc", "old", "new"), MIGRATION_TABLE)
def test_migration_table(exc: BaseException, old: str, new: str) -> None:
    assert old_failure_signature(exc) == old
    assert WEATHER_CAUSES.label(exc) == new
    # 옛 행도 같은 라벨로 읽힌다(TimeoutError 같은 표준 예외 이름은 옛 행에서 unclassified).
    legacy = WEATHER_CAUSES.prefix_of(f"[{old}] m")
    assert legacy in {new, None}


def test_no_meaningful_weather_cause_collapses_to_unknown() -> None:
    """옛 서명이 서로 다른 원인을 말하던 실패가 `unknown`으로 뭉개지지 않는다."""
    assert all(new != "unknown" for _, _, new in MIGRATION_TABLE)
    assert all(WEATHER_CAUSES.label(exc) != "unknown" for exc, _, _ in MIGRATION_TABLE)


def test_schema_drift_alert_is_continuous_across_the_deploy() -> None:
    """옛 경보 `cause=~".*SchemaDriftError.*"`가 맞던 행은 새 경보 `cause="schema_drift"`도 맞는다."""
    for exc, old, _ in MIGRATION_TABLE:
        for status in ("failed", "partial"):
            old_cause, _ = old_failing(status, f"[{old}] m")
            new_cause, _ = new_failing(status, f"[{old}] m")
            assert ("SchemaDriftError" in old_cause) == (new_cause == "schema_drift")
            fresh, _ = new_failing(status, WEATHER_CAUSES.with_prefix(exc, "m"))
            assert ("SchemaDriftError" in old_failure_signature(exc) and status == "failed") == (
                fresh == "schema_drift"
            )


def test_parent_declarations_do_not_hide_schema_drift() -> None:
    """`KrexParseError`를 parse로 선언해도 그 하위 `KrexSchemaDriftError`는 형식 변경이다."""
    assert WEATHER_CAUSES.label(_make(KrexSchemaDriftError, code="X")) == "schema_drift"
    wrapped = UpstreamBlocked("blocked")
    wrapped.failure_kind = "upstream_blocked"  # type: ignore[attr-defined]
    wrapped.__cause__ = _make(KrexServerError)
    assert WEATHER_CAUSES.label(wrapped) == "upstream_blocked"


def test_krex_errors_raised_from_none_keep_their_class_label() -> None:
    """krex는 `raise … from None`으로 원인을 지운다 — 형식 선언이 그 빈칸을 메운다."""
    try:
        try:
            raise ValueError("bad json")
        except ValueError:
            raise KrexParseError("parse") from None
    except Exception as caught:  # noqa: BLE001
        assert WEATHER_CAUSES.label(caught) == "parse"
